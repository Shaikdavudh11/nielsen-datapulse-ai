from datetime import timedelta
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from datapulse.core.database import Database
from datapulse.modules.audit.public import AuditCreate, record_event
from datapulse.modules.remediation.contracts import (
    ActionCommand,
    ActionEventView,
    ActionExecutor,
    Approval,
    ExecutionResult,
    Principal,
    RecoveryVerification,
    RecoveryVerifier,
    RemediationAction,
)
from datapulse.modules.remediation.models import RemediationActionRecord
from datapulse.modules.remediation.policy import evaluate_policy, policy_digest
from datapulse.modules.remediation.repository import RemediationRepository

REMEDIATION_SYSTEM_ACTOR = uuid5(NAMESPACE_URL, "datapulse:local-system:remediation")
PROPOSAL_TTL_SECONDS = 3600


class PermissionDenied(PermissionError):
    pass


class RemediationService:
    def __init__(self, database: Database) -> None:
        self.database = database

    def propose(self, command: ActionCommand, principal: Principal) -> RemediationAction:
        if not principal.can("remediation.propose"):
            raise PermissionDenied("Missing remediation proposal permission")
        policy = evaluate_policy(command)
        with self.database.transaction() as session:
            repo = RemediationRepository(session)
            now = repo.now()
            row = RemediationActionRecord(
                id=uuid4(),
                incident_id=command.incident_id,
                investigation_id=command.investigation_id,
                action=command.action,
                target=command.target,
                parameters=dict(command.parameters),
                state="proposed",
                created_by=principal.actor_id,
                created_at=now,
                expires_at=now + timedelta(seconds=PROPOSAL_TTL_SECONDS),
                policy=policy.model_dump(mode="json"),
                policy_digest=policy_digest(policy),
            )
            repo.add(row)
            repo.append_event(
                row.id,
                now,
                "proposed",
                principal.actor_id,
                {"action": row.action, "target": row.target, "policy_digest": row.policy_digest},
            )
            record_event(
                session,
                AuditCreate(
                    actor_id=principal.actor_id,
                    action="remediation.proposed",
                    resource_type="remediation_action",
                    resource_id=row.id,
                    request_id=row.id,
                ),
            )
            return self._view(repo, row)

    def approve(
        self, action_id: UUID, principal: Principal, reason: str
    ) -> RemediationAction:
        if not principal.can("remediation.approve"):
            raise PermissionDenied("Missing remediation approval permission")
        with self.database.transaction() as session:
            repo = RemediationRepository(session)
            row = repo.get(action_id, lock=True)
            now = repo.now()
            if row.state != "proposed":
                raise ValueError("Only proposed actions can be approved")
            if row.created_by == principal.actor_id:
                raise PermissionDenied("Self-approval is not allowed")
            if now >= row.expires_at:
                raise ValueError("Remediation proposal has expired")
            row.state = "approved"
            row.approved_by = principal.actor_id
            row.approved_at = now
            row.approval_reason = reason
            repo.append_event(row.id, now, "approved", principal.actor_id, {"reason": reason})
            record_event(
                session,
                AuditCreate(
                    actor_id=principal.actor_id,
                    action="remediation.approved",
                    resource_type="remediation_action",
                    resource_id=row.id,
                    request_id=row.id,
                ),
            )
            return self._view(repo, row)

    def reject(self, action_id: UUID, principal: Principal, reason: str) -> RemediationAction:
        if not principal.can("remediation.approve"):
            raise PermissionDenied("Missing remediation approval permission")
        with self.database.transaction() as session:
            repo = RemediationRepository(session)
            row = repo.get(action_id, lock=True)
            now = repo.now()
            if row.state != "proposed":
                raise ValueError("Only proposed actions can be rejected")
            row.state = "rejected"
            repo.append_event(row.id, now, "rejected", principal.actor_id, {"reason": reason})
            record_event(
                session,
                AuditCreate(
                    actor_id=principal.actor_id,
                    action="remediation.rejected",
                    resource_type="remediation_action",
                    resource_id=row.id,
                    request_id=row.id,
                ),
            )
            return self._view(repo, row)

    def execute(
        self,
        action_id: UUID,
        principal: Principal,
        executor: ActionExecutor,
        verifier: RecoveryVerifier,
    ) -> RemediationAction:
        if not principal.can("remediation.execute"):
            raise PermissionDenied("Missing remediation execution permission")
        action = self.get(action_id)
        self._assert_executable(action, principal)
        execution = executor.execute(action)
        if not execution.accepted:
            return self._record_execution_failure(action_id, principal, execution)
        verification = verifier.verify(action, execution)
        return self._record_execution_result(action_id, principal, execution, verification)

    def get(self, action_id: UUID) -> RemediationAction:
        with self.database.transaction() as session:
            repo = RemediationRepository(session)
            return self._view(repo, repo.get(action_id))

    def recent(self, incident_id: UUID, limit: int = 20) -> list[RemediationAction]:
        if not 1 <= limit <= 50:
            raise ValueError("History limit must be between 1 and 50")
        with self.database.transaction() as session:
            repo = RemediationRepository(session)
            return [self._view(repo, row) for row in repo.recent(incident_id, limit)]

    def list_recent(self, limit: int = 50) -> list[RemediationAction]:
        if not 1 <= limit <= 100:
            raise ValueError("History limit must be between 1 and 100")
        with self.database.transaction() as session:
            repo = RemediationRepository(session)
            return [self._view(repo, row) for row in repo.list_recent(limit)]

    def _assert_executable(self, action: RemediationAction, principal: Principal) -> None:
        if action.state not in {"proposed", "approved"}:
            raise ValueError("Remediation action is already finalized")
        if action.policy.disruptive and action.state != "approved":
            raise PermissionDenied("Disruptive actions require human approval before execution")
        if action.policy.requires_approval and action.approval is None:
            raise PermissionDenied("Required approval is missing")
        if action.created_by == principal.actor_id and action.policy.disruptive:
            raise PermissionDenied("Requester cannot execute their own disruptive action")

    def _record_execution_failure(
        self, action_id: UUID, principal: Principal, execution: ExecutionResult
    ) -> RemediationAction:
        with self.database.transaction() as session:
            repo = RemediationRepository(session)
            row = repo.get(action_id, lock=True)
            row.state = "failed"
            row.execution = execution.model_dump(mode="json")
            row.recovery_procedure = execution.rollback_procedure
            repo.append_event(
                row.id,
                execution.executed_at,
                "execution_failed",
                principal.actor_id,
                {"provider": execution.provider, "message": execution.message},
            )
            record_event(
                session,
                AuditCreate(
                    actor_id=principal.actor_id,
                    action="remediation.failed",
                    resource_type="remediation_action",
                    resource_id=row.id,
                    request_id=row.id,
                ),
            )
            return self._view(repo, row)

    def _record_execution_result(
        self,
        action_id: UUID,
        principal: Principal,
        execution: ExecutionResult,
        verification: RecoveryVerification,
    ) -> RemediationAction:
        with self.database.transaction() as session:
            repo = RemediationRepository(session)
            row = repo.get(action_id, lock=True)
            row.execution = execution.model_dump(mode="json")
            row.verification = verification.model_dump(mode="json")
            row.recovery_procedure = execution.rollback_procedure
            row.state = "succeeded" if verification.successful else "verification_failed"
            repo.append_event(
                row.id,
                execution.executed_at,
                "execution_started",
                principal.actor_id,
                {"provider": execution.provider, "api_response_ok": execution.api_response_ok},
            )
            repo.append_event(
                row.id,
                verification.checked_at,
                "verification_succeeded" if verification.successful else "verification_failed",
                REMEDIATION_SYSTEM_ACTOR,
                {
                    "checks": [
                        {"name": check.name, "status": check.status}
                        for check in verification.checks
                    ],
                    "api_response_ok": verification.api_response_ok,
                },
            )
            record_event(
                session,
                AuditCreate(
                    actor_id=principal.actor_id,
                    action=f"remediation.{row.state}",
                    resource_type="remediation_action",
                    resource_id=row.id,
                    request_id=row.id,
                ),
            )
            return self._view(repo, row)

    def _view(
        self, repo: RemediationRepository, row: RemediationActionRecord
    ) -> RemediationAction:
        approval = (
            Approval(
                actor_id=row.approved_by,
                approved_at=row.approved_at,
                reason=row.approval_reason or "approved",
            )
            if row.approved_by and row.approved_at
            else None
        )
        events = [
            ActionEventView(
                id=event.id,
                action_id=event.action_id,
                occurred_at=event.occurred_at,
                transition=event.transition,
                actor_id=event.actor_id,
                details=dict(event.details),
            )
            for event in repo.events(row.id)
        ]
        return RemediationAction(
            id=row.id,
            incident_id=row.incident_id,
            investigation_id=row.investigation_id,
            action=row.action,
            target=row.target,
            parameters=dict(row.parameters),
            state=row.state,
            created_by=row.created_by,
            created_at=row.created_at,
            expires_at=row.expires_at,
            policy=row.policy,
            policy_digest=row.policy_digest,
            approval=approval,
            execution=ExecutionResult.model_validate(row.execution) if row.execution else None,
            verification=RecoveryVerification.model_validate(row.verification)
            if row.verification
            else None,
            recovery_procedure=row.recovery_procedure,
            events=events,
        )
