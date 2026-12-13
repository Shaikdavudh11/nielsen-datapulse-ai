"""Stateful closed-loop incident workbench with RBAC and dual-actor audit."""

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from fastapi import APIRouter, Header, Request, Response
from pydantic import AwareDatetime, Field

from datapulse.api.v1.platform_common import (
    DEMO_GROUP,
    DEMO_JOB_ID,
    StrictModel,
    build_recovery_checks,
)
from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.core.errors import ApplicationError
from datapulse.core.investigation_config import InvestigationConfig
from datapulse.core.reliability_config import ReliabilityPolicy, RuleName
from datapulse.modules.audit.public import (
    AuditCreate,
    AuditEvent,
    list_recent_events,
    record_event,
)
from datapulse.modules.incidents.public import IncidentService, IncidentView
from datapulse.modules.investigation.public import (
    Capability,
    DataOpsOrchestrator,
    Evidence,
    EvidenceData,
    InvestigationReport,
    InvestigationRun,
    InvestigationService,
    WorkloadEvidence,
    question_intent,
)
from datapulse.modules.remediation.public import (
    ActionCommand,
    ActionEventView,
    ActionKind,
    Approval,
    CheckName,
    ExecutionResult,
    PolicyViolation,
    Principal,
    RecoveryVerification,
    RemediationAction,
    RemediationService,
    evaluate_policy,
)
from datapulse.modules.telemetry.public import JobEvidence, ReliabilitySnapshot, evaluate

router = APIRouter(prefix="/platform/workbench", tags=["platform-workbench"])

WorkspaceRole = Literal["viewer", "operator", "approver"]
IncidentPreset = Literal[
    "consumer_lag",
    "etl_failure",
    "schema_drift",
    "incomplete_dataset",
]

DEFAULT_ACTORS: dict[WorkspaceRole, str] = {
    "viewer": "viewer-guest",
    "operator": "operator-alice",
    "approver": "approver-bob",
}

ROLE_PERMISSIONS: dict[WorkspaceRole, tuple[str, ...]] = {
    "viewer": (),
    "operator": ("incident.manage", "investigation.run", "remediation.propose"),
    "approver": (
        "incident.manage",
        "investigation.run",
        "remediation.propose",
        "remediation.approve",
        "remediation.execute",
    ),
}


class RoleSpec(StrictModel):
    role: WorkspaceRole
    default_actor: str
    permissions: tuple[str, ...]
    summary: str


class WorkbenchInvestigationSummary(StrictModel):
    id: UUID
    incident_id: UUID
    state: Literal["running", "completed", "partial"]
    provider: Literal["offline", "openai"]
    created_at: AwareDatetime
    finished_at: AwareDatetime | None
    intent: list[Capability]
    report: InvestigationReport | None = None


class WorkbenchStateResponse(StrictModel):
    generated_at: AwareDatetime
    persistence_mode: Literal["postgresql", "memory_demo"]
    disclosure: str
    active_role: WorkspaceRole
    active_actor: str
    roles: tuple[RoleSpec, ...]
    incidents: tuple[IncidentView, ...]
    investigations: tuple[WorkbenchInvestigationSummary, ...]
    actions: tuple[RemediationAction, ...]
    audit_logs: tuple[AuditEvent, ...]


class OpenIncidentRequest(StrictModel):
    preset: IncidentPreset = "consumer_lag"


class InvestigateIncidentRequest(StrictModel):
    question: str = Field(
        default="Why did this pipeline fail and what is the workload status?",
        min_length=1,
        max_length=1000,
    )


class ProposeActionRequest(StrictModel):
    incident_id: UUID
    investigation_id: UUID | None = None
    action: ActionKind = "restart_workload"
    target: str = Field(default="consumer", min_length=1, max_length=80)
    desired_replicas: int | None = Field(default=None, ge=1, le=20, strict=True)
    current_replicas: int | None = Field(default=None, ge=1, le=20, strict=True)
    record_count: int | None = Field(default=None, ge=1, le=100000, strict=True)
    message: str | None = Field(default=None, max_length=200)


class ApproveActionRequest(StrictModel):
    decision: Literal["approve", "reject"] = "approve"
    reason: str = Field(
        default="Verified incident evidence and rollback plan.",
        min_length=1,
        max_length=240,
    )
    simulate_api_ok: bool = True
    unhealthy_checks: tuple[CheckName, ...] = ()


@dataclass
class _MemoryWorkbenchStore:
    incidents: list[IncidentView] = field(default_factory=list)
    investigations: list[WorkbenchInvestigationSummary] = field(default_factory=list)
    actions: list[RemediationAction] = field(default_factory=list)
    audit_logs: list[AuditEvent] = field(default_factory=list)
    next_action_event_id: int = 1

    def record_audit(
        self, actor_id: UUID, action: str, resource_type: str, resource_id: UUID
    ) -> None:
        self.audit_logs.insert(
            0,
            AuditEvent(
                id=uuid4(),
                occurred_at=datetime.now(UTC),
                actor_id=actor_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                request_id=resource_id,
            ),
        )


def _memory_store(request: Request) -> _MemoryWorkbenchStore:
    store = getattr(request.app.state, "workbench_store", None)
    if store is None:
        store = _MemoryWorkbenchStore()
        request.app.state.workbench_store = store
    return store


def _resolve_principal(
    role: WorkspaceRole, actor_header: str | None
) -> tuple[WorkspaceRole, str, UUID]:
    actor = (actor_header or DEFAULT_ACTORS[role]).strip()
    if not actor or len(actor) > 64:
        raise ApplicationError("validation_error", "Invalid workspace actor header.", 422)
    actor_id = uuid5(NAMESPACE_URL, f"datapulse:workspace-actor:{actor}")
    return role, actor, actor_id


def _require_permission(
    role: WorkspaceRole, actor_header: str | None, permission: str
) -> tuple[WorkspaceRole, str, UUID]:
    resolved_role, actor, actor_id = _resolve_principal(role, actor_header)
    if permission not in ROLE_PERMISSIONS[resolved_role]:
        raise ApplicationError(
            "permission_denied",
            f"Role '{resolved_role}' lacks '{permission}' permission.",
            403,
        )
    return resolved_role, actor, actor_id


def _role_specs() -> tuple[RoleSpec, ...]:
    return (
        RoleSpec(
            role="viewer",
            default_actor=DEFAULT_ACTORS["viewer"],
            permissions=ROLE_PERMISSIONS["viewer"],
            summary="Read-only visibility across incidents, remediations, and audit records.",
        ),
        RoleSpec(
            role="operator",
            default_actor=DEFAULT_ACTORS["operator"],
            permissions=ROLE_PERMISSIONS["operator"],
            summary="Opens incidents, runs investigations, and proposes remediation actions.",
        ),
        RoleSpec(
            role="approver",
            default_actor=DEFAULT_ACTORS["approver"],
            permissions=ROLE_PERMISSIONS["approver"],
            summary=(
                "Approves/rejects proposals from other actors and executes 6-check verification."
            ),
        ),
    )


def _snapshot_for_preset(preset: IncidentPreset, now: datetime) -> ReliabilitySnapshot:
    if preset == "etl_failure":
        return ReliabilitySnapshot(
            observed_at=now,
            group=DEMO_GROUP,
            job_id=DEMO_JOB_ID,
            coverage_start=now - timedelta(minutes=10),
            heartbeat_at=now - timedelta(seconds=5),
            consumer_running=True,
            lag=250,
            last_processed_at=now - timedelta(seconds=60),
            failed=True,
            schema_drift=0,
            duplicates=0,
            missing=0,
            stored_in_window=12,
            completeness=1.0,
        )
    if preset == "schema_drift":
        return ReliabilitySnapshot(
            observed_at=now,
            group=DEMO_GROUP,
            job_id=DEMO_JOB_ID,
            coverage_start=now - timedelta(minutes=10),
            heartbeat_at=now - timedelta(seconds=5),
            consumer_running=True,
            lag=120,
            last_processed_at=now - timedelta(seconds=45),
            failed=False,
            schema_drift=2,
            duplicates=0,
            missing=0,
            stored_in_window=12,
            completeness=1.0,
        )
    if preset == "incomplete_dataset":
        return ReliabilitySnapshot(
            observed_at=now,
            group=DEMO_GROUP,
            job_id=DEMO_JOB_ID,
            coverage_start=now - timedelta(minutes=10),
            heartbeat_at=now - timedelta(seconds=5),
            consumer_running=True,
            lag=90,
            last_processed_at=now - timedelta(seconds=35),
            failed=False,
            schema_drift=0,
            duplicates=0,
            missing=3,
            stored_in_window=9,
            completeness=0.75,
        )
    return ReliabilitySnapshot(
        observed_at=now,
        group=DEMO_GROUP,
        job_id=DEMO_JOB_ID,
        coverage_start=now - timedelta(minutes=10),
        heartbeat_at=now - timedelta(seconds=5),
        consumer_running=True,
        lag=1650,
        last_processed_at=now - timedelta(seconds=180),
        failed=False,
        schema_drift=0,
        duplicates=0,
        missing=0,
        stored_in_window=15,
        completeness=1.0,
    )


def _preset_rule(preset: IncidentPreset) -> tuple[RuleName, Literal["warning", "critical"]]:
    if preset == "etl_failure":
        return "etl_failure", "critical"
    if preset == "schema_drift":
        return "schema_drift", "critical"
    if preset == "incomplete_dataset":
        return "dataset_completeness", "critical"
    return "consumer_lag", "warning"


class _WorkbenchEvidenceSource:
    def __init__(self, incident: IncidentView, now: datetime) -> None:
        self.incident = incident
        self.now = now
        preset: IncidentPreset = (
            "etl_failure"
            if incident.rule == "etl_failure"
            else (
                "schema_drift"
                if incident.rule == "schema_drift"
                else (
                    "incomplete_dataset"
                    if incident.rule in {"dataset_completeness", "missing_records"}
                    else "consumer_lag"
                )
            )
        )
        self.snapshot = _snapshot_for_preset(preset, now)

    def get(self, capability: Capability) -> Evidence:
        if capability in {"pipeline", "kafka"}:
            return Evidence.create(
                source=capability,
                observed_at=self.snapshot.observed_at,
                collected_at=self.now,
                status="available",
                reason="collected",
                data=EvidenceData(snapshot=self.snapshot),
            )
        if capability == "etl":
            job = JobEvidence.model_validate(
                {
                    "job_id": DEMO_JOB_ID,
                    "state": "failed" if self.incident.rule == "etl_failure" else "completed",
                    "attempt": 3 if self.incident.rule == "etl_failure" else 1,
                    "history": [
                        {
                            "state": "failed"
                            if self.incident.rule == "etl_failure"
                            else "completed",
                            "attempt": 3 if self.incident.rule == "etl_failure" else 1,
                            "at": self.now - timedelta(seconds=30),
                            "code": "incomplete_input"
                            if self.incident.rule == "etl_failure"
                            else None,
                        }
                    ],
                }
            )
            return Evidence.create(
                source="etl",
                observed_at=self.now - timedelta(seconds=30),
                collected_at=self.now,
                status="available",
                reason="collected",
                data=EvidenceData(job=job),
            )
        return Evidence.create(
            source="kubernetes",
            observed_at=self.now - timedelta(seconds=15),
            collected_at=self.now,
            status="available",
            reason="collected",
            data=EvidenceData(
                workloads=[
                    WorkloadEvidence(
                        workload="consumer",
                        pods=2,
                        ready=1 if self.incident.rule == "consumer_lag" else 2,
                        restarts=2 if self.incident.rule == "consumer_lag" else 0,
                        reasons=["OOMKilled"] if self.incident.rule == "consumer_lag" else [],
                    )
                ]
            ),
        )


def _run_orchestrator(
    investigation_id: UUID, incident: IncidentView, question: str, now: datetime
) -> InvestigationReport:
    policy = ReliabilityPolicy()
    snapshot = _snapshot_for_preset(
        "etl_failure"
        if incident.rule == "etl_failure"
        else (
            "schema_drift"
            if incident.rule == "schema_drift"
            else (
                "incomplete_dataset"
                if incident.rule in {"dataset_completeness", "missing_records"}
                else "consumer_lag"
            )
        ),
        now,
    )
    rules = evaluate(snapshot, policy)
    rule_result = next((r for r in rules if r.rule == incident.rule), rules[0])
    incident_evidence = Evidence.create(
        source="incident",
        observed_at=incident.last_seen_at,
        collected_at=now,
        status="available",
        reason="collected",
        data=EvidenceData(result=rule_result),
    )
    orchestrator = DataOpsOrchestrator(
        InvestigationConfig(), policy, _WorkbenchEvidenceSource(incident, now)
    )
    return orchestrator.run(investigation_id, incident.id, question, incident_evidence)


def _build_state_response(
    request: Request, role: WorkspaceRole, actor: str
) -> WorkbenchStateResponse:
    now = datetime.now(UTC)
    database: Database | None = getattr(request.app.state, "database", None)
    if database is not None:
        with database.transaction() as session:
            incidents = tuple(IncidentService(session).list_incidents(limit=30))
            audits = tuple(list_recent_events(session, limit=50))
        raw_investigations = InvestigationService(database).recent(limit=20)
        investigations = tuple(
            WorkbenchInvestigationSummary.model_validate(
                InvestigationRun.model_validate(item).model_dump(
                    include={
                        "id",
                        "incident_id",
                        "state",
                        "provider",
                        "created_at",
                        "finished_at",
                        "intent",
                        "report",
                    }
                )
            )
            for item in raw_investigations
        )
        actions = tuple(RemediationService(database).list_recent(limit=30))
        return WorkbenchStateResponse(
            generated_at=now,
            persistence_mode="postgresql",
            disclosure=(
                "PostgreSQL persistence active with local workspace RBAC role simulation "
                "(not hosted OIDC)."
            ),
            active_role=role,
            active_actor=actor,
            roles=_role_specs(),
            incidents=incidents,
            investigations=investigations,
            actions=actions,
            audit_logs=audits,
        )

    store = _memory_store(request)
    return WorkbenchStateResponse(
        generated_at=now,
        persistence_mode="memory_demo",
        disclosure=(
            "Standalone in-memory demo persistence (DATAPULSE_DATABASE_URL is not set); "
            "workspace RBAC role simulation is not hosted OIDC."
        ),
        active_role=role,
        active_actor=actor,
        roles=_role_specs(),
        incidents=tuple(store.incidents),
        investigations=tuple(store.investigations),
        actions=tuple(store.actions),
        audit_logs=tuple(store.audit_logs[:50]),
    )


@router.get("", response_model=WorkbenchStateResponse, operation_id="get_workbench_state")
async def get_workbench_state(
    request: Request,
    response: Response,
    role_header: Annotated[WorkspaceRole, Header(alias="X-Datapulse-Role")] = "viewer",
    actor_header: Annotated[str | None, Header(alias="X-Datapulse-Actor")] = None,
) -> WorkbenchStateResponse:
    response.headers["Cache-Control"] = "no-store"
    role, actor, _ = _resolve_principal(role_header, actor_header)
    return _build_state_response(request, role, actor)


@router.post(
    "/incidents",
    response_model=WorkbenchStateResponse,
    operation_id="workbench_open_incident",
)
async def workbench_open_incident(
    payload: OpenIncidentRequest,
    request: Request,
    response: Response,
    role_header: Annotated[WorkspaceRole, Header(alias="X-Datapulse-Role")] = "viewer",
    actor_header: Annotated[str | None, Header(alias="X-Datapulse-Actor")] = None,
) -> WorkbenchStateResponse:
    response.headers["Cache-Control"] = "no-store"
    role, actor, actor_id = _require_permission(role_header, actor_header, "incident.manage")
    now = datetime.now(UTC)
    database: Database | None = getattr(request.app.state, "database", None)
    if database is not None:
        snapshot = _snapshot_for_preset(payload.preset, now)
        with database.transaction() as session:
            report = IncidentService(session).evaluate(snapshot, ReliabilityPolicy())
            opened_ids = [d.incident_id for d in report.decisions if d.incident_id is not None]
            if opened_ids:
                record_event(
                    session,
                    AuditCreate(
                        actor_id=actor_id,
                        action="workbench.incident_triggered",
                        resource_type="incident",
                        resource_id=opened_ids[0],
                        request_id=opened_ids[0],
                    ),
                )
        return _build_state_response(request, role, actor)

    store = _memory_store(request)
    rule, severity = _preset_rule(payload.preset)
    existing = next(
        (item for item in store.incidents if item.rule == rule and item.status == "open"),
        None,
    )
    if existing is None:
        incident = IncidentView(
            id=uuid4(),
            rule=rule,
            group=DEMO_GROUP,
            job_id=DEMO_JOB_ID if rule == "etl_failure" else None,
            severity=severity,
            status="open",
            opened_at=now,
            last_seen_at=now,
            resolved_at=None,
        )
        store.incidents.insert(0, incident)
        store.record_audit(actor_id, "reliability.incident_opened", "incident", incident.id)
    else:
        idx = store.incidents.index(existing)
        store.incidents[idx] = existing.model_copy(update={"last_seen_at": now})
        store.record_audit(actor_id, "reliability.incident_correlated", "incident", existing.id)
    return _build_state_response(request, role, actor)


@router.post(
    "/incidents/{incident_id}/investigate",
    response_model=WorkbenchStateResponse,
    operation_id="workbench_investigate_incident",
)
async def workbench_investigate_incident(
    incident_id: UUID,
    payload: InvestigateIncidentRequest,
    request: Request,
    response: Response,
    role_header: Annotated[WorkspaceRole, Header(alias="X-Datapulse-Role")] = "viewer",
    actor_header: Annotated[str | None, Header(alias="X-Datapulse-Actor")] = None,
) -> WorkbenchStateResponse:
    response.headers["Cache-Control"] = "no-store"
    role, actor, actor_id = _require_permission(role_header, actor_header, "investigation.run")
    now = datetime.now(UTC)
    database: Database | None = getattr(request.app.state, "database", None)
    if database is not None:
        with database.transaction() as session:
            try:
                incident = IncidentService(session).get(incident_id)
            except KeyError:
                raise ApplicationError("not_found", "Incident was not found.", 404) from None
        investigation_id = uuid4()
        settings: Settings = request.app.state.settings
        intent = question_intent(payload.question.strip(), incident.rule)
        service = InvestigationService(database)
        service.start(investigation_id, incident.id, payload.question.strip(), intent, settings)
        report = _run_orchestrator(investigation_id, incident, payload.question.strip(), now)
        service.finish(report)
        with database.transaction() as session:
            record_event(
                session,
                AuditCreate(
                    actor_id=actor_id,
                    action="workbench.investigation_completed",
                    resource_type="investigation",
                    resource_id=investigation_id,
                    request_id=investigation_id,
                ),
            )
        return _build_state_response(request, role, actor)

    store = _memory_store(request)
    target_incident = next((item for item in store.incidents if item.id == incident_id), None)
    if target_incident is None:
        raise ApplicationError("not_found", "Incident was not found.", 404)
    investigation_id = uuid4()
    report = _run_orchestrator(investigation_id, target_incident, payload.question.strip(), now)
    store.investigations.insert(
        0,
        WorkbenchInvestigationSummary(
            id=investigation_id,
            incident_id=target_incident.id,
            state=report.state,
            provider="offline",
            created_at=now,
            finished_at=datetime.now(UTC),
            intent=report.intent,
            report=report,
        ),
    )
    store.record_audit(
        actor_id, "investigation.completed", "investigation", investigation_id
    )
    return _build_state_response(request, role, actor)


@router.post(
    "/actions",
    response_model=WorkbenchStateResponse,
    operation_id="workbench_propose_action",
)
async def workbench_propose_action(
    payload: ProposeActionRequest,
    request: Request,
    response: Response,
    role_header: Annotated[WorkspaceRole, Header(alias="X-Datapulse-Role")] = "viewer",
    actor_header: Annotated[str | None, Header(alias="X-Datapulse-Actor")] = None,
) -> WorkbenchStateResponse:
    response.headers["Cache-Control"] = "no-store"
    role, actor, actor_id = _require_permission(role_header, actor_header, "remediation.propose")
    params: dict[str, int | str | bool] = {}
    if payload.action == "scale_workload":
        params["current_replicas"] = payload.current_replicas or 1
        params["desired_replicas"] = payload.desired_replicas or 2
    elif payload.action == "reprocess_records":
        params["record_count"] = payload.record_count or 100
    elif payload.action == "retry_processing_job":
        params["job_id"] = str(DEMO_JOB_ID)
    elif payload.action == "notify_operators" and payload.message:
        params["message"] = payload.message

    try:
        command = ActionCommand(
            incident_id=payload.incident_id,
            investigation_id=payload.investigation_id,
            action=payload.action,
            target=payload.target,
            parameters=params,
        )
        policy = evaluate_policy(command)
    except (PolicyViolation, ValueError) as error:
        raise ApplicationError("policy_violation", str(error), 422) from None

    database: Database | None = getattr(request.app.state, "database", None)
    if database is not None:
        with database.transaction() as session:
            try:
                IncidentService(session).get(payload.incident_id)
            except KeyError:
                raise ApplicationError("not_found", "Incident was not found.", 404) from None
        principal = Principal(actor_id=actor_id, permissions=("remediation.propose",))
        RemediationService(database).propose(command, principal)
        return _build_state_response(request, role, actor)

    store = _memory_store(request)
    if not any(item.id == payload.incident_id for item in store.incidents):
        raise ApplicationError("not_found", "Incident was not found.", 404)
    now = datetime.now(UTC)
    action_id = uuid4()
    digest = sha256(
        json.dumps(policy.model_dump(mode="json"), sort_keys=True).encode()
    ).hexdigest()
    event_id = store.next_action_event_id
    store.next_action_event_id += 1
    action = RemediationAction(
        id=action_id,
        incident_id=payload.incident_id,
        investigation_id=payload.investigation_id,
        action=payload.action,
        target=payload.target,
        parameters=params,
        state="proposed",
        created_by=actor_id,
        created_at=now,
        expires_at=now + timedelta(hours=1),
        policy=policy,
        policy_digest=digest,
        events=[
            ActionEventView(
                id=event_id,
                action_id=action_id,
                occurred_at=now,
                transition="proposed",
                actor_id=actor_id,
                details={"action": payload.action, "target": payload.target},
            )
        ],
    )
    store.actions.insert(0, action)
    store.record_audit(actor_id, "remediation.proposed", "remediation_action", action_id)
    return _build_state_response(request, role, actor)


@router.post(
    "/actions/{action_id}/approve",
    response_model=WorkbenchStateResponse,
    operation_id="workbench_decide_action",
)
async def workbench_decide_action(
    action_id: UUID,
    payload: ApproveActionRequest,
    request: Request,
    response: Response,
    role_header: Annotated[WorkspaceRole, Header(alias="X-Datapulse-Role")] = "viewer",
    actor_header: Annotated[str | None, Header(alias="X-Datapulse-Actor")] = None,
) -> WorkbenchStateResponse:
    response.headers["Cache-Control"] = "no-store"
    role, actor, actor_id = _require_permission(role_header, actor_header, "remediation.approve")
    now = datetime.now(UTC)

    class _BoundedExecutor:
        def execute(self, action: RemediationAction) -> ExecutionResult:
            return ExecutionResult(
                accepted=payload.simulate_api_ok,
                executed_at=now,
                provider="simulation",
                message=(
                    "Bounded remediation executed in workbench simulation."
                    if payload.simulate_api_ok
                    else "Provider rejected execution request."
                ),
                rollback_procedure=action.policy.rollback,
                api_response_ok=payload.simulate_api_ok,
            )

    class _BoundedVerifier:
        def verify(
            self, action: RemediationAction, execution: ExecutionResult
        ) -> RecoveryVerification:
            checks = build_recovery_checks(
                now,
                unhealthy=set(payload.unhealthy_checks),
                evidence_prefix="verified in workbench closed-loop flow",
            )
            return RecoveryVerification(
                checked_at=now, checks=checks, api_response_ok=execution.api_response_ok
            )

    database: Database | None = getattr(request.app.state, "database", None)
    if database is not None:
        service = RemediationService(database)
        principal = Principal(
            actor_id=actor_id, permissions=("remediation.approve", "remediation.execute")
        )
        try:
            if payload.decision == "reject":
                service.reject(action_id, principal, payload.reason)
            else:
                approved = service.approve(action_id, principal, payload.reason)
                completed = service.execute(
                    approved.id, principal, _BoundedExecutor(), _BoundedVerifier()
                )
                if completed.state == "succeeded":
                    with database.transaction() as session:
                        IncidentService(session).resolve(
                            completed.incident_id,
                            actor_id,
                            now,
                            f"Resolved after verified {completed.action}",
                        )
        except KeyError:
            raise ApplicationError("not_found", "Remediation action was not found.", 404) from None
        except PermissionError as error:
            raise ApplicationError("permission_denied", str(error), 403) from None
        except ValueError as error:
            raise ApplicationError("conflict", str(error), 409) from None
        return _build_state_response(request, role, actor)

    store = _memory_store(request)
    index = next((idx for idx, item in enumerate(store.actions) if item.id == action_id), None)
    if index is None:
        raise ApplicationError("not_found", "Remediation action was not found.", 404)
    action = store.actions[index]
    if action.state != "proposed":
        raise ApplicationError("conflict", "Only proposed actions can be decided.", 409)
    if payload.decision == "approve" and action.created_by == actor_id:
        raise ApplicationError(
            "permission_denied",
            "Self-approval is not allowed: approver must differ from proposer.",
            403,
        )

    events = list(action.events)

    def append_action_event(
        transition: Literal[
            "approved",
            "rejected",
            "execution_started",
            "execution_failed",
            "verification_succeeded",
            "verification_failed",
        ],
        details: dict[str, object],
    ) -> None:
        eid = store.next_action_event_id
        store.next_action_event_id += 1
        events.append(
            ActionEventView(
                id=eid,
                action_id=action.id,
                occurred_at=now,
                transition=transition,
                actor_id=actor_id,
                details=details,
            )
        )

    if payload.decision == "reject":
        append_action_event("rejected", {"reason": payload.reason})
        store.actions[index] = action.model_copy(update={"state": "rejected", "events": events})
        store.record_audit(actor_id, "remediation.rejected", "remediation_action", action.id)
        return _build_state_response(request, role, actor)

    approval = Approval(actor_id=actor_id, approved_at=now, reason=payload.reason)
    append_action_event("approved", {"reason": payload.reason})
    store.record_audit(actor_id, "remediation.approved", "remediation_action", action.id)

    execution = _BoundedExecutor().execute(action)
    if not execution.accepted:
        append_action_event("execution_failed", {"message": execution.message})
        store.actions[index] = action.model_copy(
            update={
                "state": "failed",
                "approval": approval,
                "execution": execution,
                "recovery_procedure": execution.rollback_procedure,
                "events": events,
            }
        )
        store.record_audit(actor_id, "remediation.failed", "remediation_action", action.id)
        return _build_state_response(request, role, actor)

    verification = _BoundedVerifier().verify(action, execution)
    final_state: Literal["succeeded", "verification_failed"] = (
        "succeeded" if verification.successful else "verification_failed"
    )
    append_action_event("execution_started", {"api_response_ok": execution.api_response_ok})
    append_action_event(
        "verification_succeeded" if verification.successful else "verification_failed",
        {"checks_passed": sum(1 for c in verification.checks if c.status == "healthy")},
    )
    store.actions[index] = action.model_copy(
        update={
            "state": final_state,
            "approval": approval,
            "execution": execution,
            "verification": verification,
            "recovery_procedure": execution.rollback_procedure,
            "events": events,
        }
    )
    store.record_audit(actor_id, f"remediation.{final_state}", "remediation_action", action.id)

    if verification.successful:
        inc_index = next(
            (i for i, inc in enumerate(store.incidents) if inc.id == action.incident_id), None
        )
        if inc_index is not None:
            inc = store.incidents[inc_index]
            if inc.status == "open":
                store.incidents[inc_index] = inc.model_copy(
                    update={"status": "resolved", "resolved_at": now, "last_seen_at": now}
                )
                store.record_audit(actor_id, "incident.resolved", "incident", inc.id)

    return _build_state_response(request, role, actor)


@router.post(
    "/reset",
    response_model=WorkbenchStateResponse,
    operation_id="workbench_reset_demo",
)
async def workbench_reset_demo(
    request: Request,
    response: Response,
    role_header: Annotated[WorkspaceRole, Header(alias="X-Datapulse-Role")] = "viewer",
    actor_header: Annotated[str | None, Header(alias="X-Datapulse-Actor")] = None,
) -> WorkbenchStateResponse:
    response.headers["Cache-Control"] = "no-store"
    role, actor, _ = _require_permission(role_header, actor_header, "incident.manage")
    if getattr(request.app.state, "database", None) is not None:
        raise ApplicationError(
            "conflict", "Reset is only available in memory_demo mode.", 409
        )
    request.app.state.workbench_store = _MemoryWorkbenchStore()
    return _build_state_response(request, role, actor)
