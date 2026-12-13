"""Shared demo evidence and strict API models for platform endpoints."""

from datetime import datetime, timedelta
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import Request
from pydantic import BaseModel, ConfigDict

from datapulse.adapters.objects import ObjectStore
from datapulse.core.investigation_config import InvestigationConfig
from datapulse.core.root_cause_config import RootCausePolicy
from datapulse.modules.catalog.public import default_graph
from datapulse.modules.incidents.public import IncidentView
from datapulse.modules.investigation.public import (
    InvestigationReport,
    InvestigationRun,
    RootCauseAnalysis,
    correlate,
)
from datapulse.modules.remediation.public import (
    POLICIES,
    ActionCommand,
    ActionEventView,
    Approval,
    CheckName,
    ExecutionResult,
    RecoveryCheck,
    RecoveryVerification,
    RemediationAction,
    evaluate_policy,
)
from datapulse.modules.reporting.public import (
    ReportBundle,
    ReportingService,
    simulated_cost_snapshot,
)
from datapulse.modules.telemetry.public import (
    KINDS,
    Coverage,
    LiveStackStats,
    ReliabilitySnapshot,
    RuleResult,
    Signal,
    SignalBundle,
    collect_live_stack_stats,
)

DEMO_GROUP = "platform-demo"
DEMO_JOB_ID = UUID("00000000-0000-0000-0000-000000000777")
DEMO_INCIDENT_ID = UUID("00000000-0000-0000-0000-000000000111")
DEMO_INVESTIGATION_ID = UUID("00000000-0000-0000-0000-000000000222")
DEMO_ACTION_ID = UUID("00000000-0000-0000-0000-000000000333")
OPERATOR_ACTOR_ID = UUID("00000000-0000-0000-0000-000000000001")
APPROVER_ACTOR_ID = UUID("00000000-0000-0000-0000-000000000002")

RECOVERY_CHECK_NAMES: tuple[CheckName, ...] = (
    "pipeline_health",
    "consumer_lag",
    "data_freshness",
    "processing_success",
    "data_completeness",
    "downstream_health",
)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class RemediationScenario(StrictModel):
    name: str
    state: Literal["blocked", "verified", "verification_failed", "failed"]
    action: str
    target: str
    requires_approval: bool
    disruptive: bool
    api_response_ok: bool
    recovery_verified: bool
    checks: tuple[RecoveryCheck, ...]
    guardrail: str
    rollback_procedure: str = "manual_recovery"


def build_snapshot(now: datetime) -> ReliabilitySnapshot:
    return ReliabilitySnapshot(
        observed_at=now,
        group=DEMO_GROUP,
        job_id=DEMO_JOB_ID,
        coverage_start=now - timedelta(minutes=10),
        heartbeat_at=now - timedelta(seconds=30),
        consumer_running=True,
        lag=1260,
        last_processed_at=now - timedelta(seconds=420),
        failed=True,
        schema_drift=1,
        duplicates=7,
        missing=18,
        stored_in_window=42,
        completeness=0.91,
    )


def build_demo_bundle(snapshot: ReliabilitySnapshot, now: datetime) -> SignalBundle:
    return SignalBundle(
        signals=(
            Signal(
                kind="kafka_status",
                component="consumer",
                code="lag_high",
                observed_at=now - timedelta(seconds=180),
                collected_at=now,
                value=float(snapshot.lag or 0),
                threshold=1000.0,
                unit="records",
                group=DEMO_GROUP,
                job_id=DEMO_JOB_ID,
                reference="demo:kafka-lag",
                origin="simulation",
            ),
            Signal(
                kind="etl_history",
                component="etl",
                code="schema_rejected",
                observed_at=now - timedelta(seconds=120),
                collected_at=now,
                group=DEMO_GROUP,
                job_id=DEMO_JOB_ID,
                reference="demo:schema-rejected",
                origin="simulation",
            ),
            Signal(
                kind="metric",
                component="dataset",
                code="dataset_incomplete",
                observed_at=now - timedelta(seconds=90),
                collected_at=now,
                value=snapshot.completeness,
                threshold=1.0,
                unit="ratio",
                group=DEMO_GROUP,
                job_id=DEMO_JOB_ID,
                reference="demo:dataset-incomplete",
                origin="simulation",
            ),
        ),
        coverage=tuple(
            Coverage(kind=kind, status="available", reason="collected") for kind in KINDS
        ),
        origin="simulation",
    )


def build_analysis(snapshot: ReliabilitySnapshot, now: datetime) -> RootCauseAnalysis:
    return correlate(
        default_graph(),
        build_demo_bundle(snapshot, now),
        "consumer",
        DEMO_GROUP,
        DEMO_JOB_ID,
        now - timedelta(seconds=180),
        now,
        RootCausePolicy(),
    )


def build_recovery_checks(
    now: datetime,
    unhealthy: set[CheckName] | None = None,
    unknown: set[CheckName] | None = None,
    evidence_prefix: str = "check collected after bounded demo action",
) -> tuple[RecoveryCheck, ...]:
    unhealthy_set = unhealthy or set()
    unknown_set = unknown or set()
    return tuple(
        RecoveryCheck(
            name=name,
            status=(
                "unhealthy"
                if name in unhealthy_set
                else ("unknown" if name in unknown_set else "healthy")
            ),
            observed_at=now,
            evidence=f"{name} {evidence_prefix}",
        )
        for name in RECOVERY_CHECK_NAMES
    )


def build_remediation_scenarios(now: datetime) -> tuple[RemediationScenario, ...]:
    retry_cmd = ActionCommand(
        incident_id=DEMO_INCIDENT_ID,
        action="retry_processing_job",
        target="job",
        parameters={"job_id": str(DEMO_JOB_ID)},
    )
    restart_cmd = ActionCommand(
        incident_id=DEMO_INCIDENT_ID,
        action="restart_workload",
        target="consumer",
    )
    scale_cmd = ActionCommand(
        incident_id=DEMO_INCIDENT_ID,
        action="scale_workload",
        target="consumer",
        parameters={"current_replicas": 1, "desired_replicas": 2},
    )
    retry_policy = evaluate_policy(retry_cmd)
    restart_policy = evaluate_policy(restart_cmd)
    scale_policy = evaluate_policy(scale_cmd)

    verified_checks = build_recovery_checks(
        now, evidence_prefix="passed after approved retry job execution"
    )
    restart_verified_checks = build_recovery_checks(
        now, evidence_prefix="passed after dual-actor approved consumer restart"
    )
    scale_failed_checks = build_recovery_checks(
        now,
        unhealthy={"consumer_lag", "downstream_health"},
        evidence_prefix="remained unhealthy despite 200 OK scale API response",
    )
    restart_failed_checks = build_recovery_checks(
        now,
        unhealthy={"consumer_lag", "downstream_health"},
        unknown={"data_freshness"},
        evidence_prefix="failed recovery verification after synthetic restart",
    )

    return (
        RemediationScenario(
            name="Approved retry job with verified recovery",
            state="verified",
            action=retry_cmd.action,
            target=retry_cmd.target,
            requires_approval=retry_policy.requires_approval,
            disruptive=retry_policy.disruptive,
            api_response_ok=True,
            recovery_verified=RecoveryVerification(
                checked_at=now, checks=verified_checks, api_response_ok=True
            ).successful,
            checks=verified_checks,
            guardrail=(
                "Requires separate approver and verifies all 6 health checks before completion."
            ),
            rollback_procedure=retry_policy.rollback,
        ),
        RemediationScenario(
            name="Disruptive restart blocked without approval",
            state="blocked",
            action=restart_cmd.action,
            target=restart_cmd.target,
            requires_approval=restart_policy.requires_approval,
            disruptive=restart_policy.disruptive,
            api_response_ok=False,
            recovery_verified=False,
            checks=(),
            guardrail="Disruptive actions stay blocked until a different principal approves.",
            rollback_procedure=restart_policy.rollback,
        ),
        RemediationScenario(
            name="Scale workload API accepted but recovery failed",
            state="verification_failed",
            action=scale_cmd.action,
            target=scale_cmd.target,
            requires_approval=scale_policy.requires_approval,
            disruptive=scale_policy.disruptive,
            api_response_ok=True,
            recovery_verified=RecoveryVerification(
                checked_at=now, checks=scale_failed_checks, api_response_ok=True
            ).successful,
            checks=scale_failed_checks,
            guardrail="API success alone never counts as recovery while checks stay unhealthy.",
            rollback_procedure=scale_policy.rollback,
        ),
        RemediationScenario(
            name="Approved restart with full recovery verification",
            state="verified",
            action=restart_cmd.action,
            target=restart_cmd.target,
            requires_approval=restart_policy.requires_approval,
            disruptive=restart_policy.disruptive,
            api_response_ok=True,
            recovery_verified=RecoveryVerification(
                checked_at=now, checks=restart_verified_checks, api_response_ok=True
            ).successful,
            checks=restart_verified_checks,
            guardrail="Dual-actor approval recorded; all 6 downstream health checks verified.",
            rollback_procedure=restart_policy.rollback,
        ),
        RemediationScenario(
            name="Restart accepted by provider but freshness unknown",
            state="verification_failed",
            action=restart_cmd.action,
            target=restart_cmd.target,
            requires_approval=restart_policy.requires_approval,
            disruptive=restart_policy.disruptive,
            api_response_ok=True,
            recovery_verified=RecoveryVerification(
                checked_at=now, checks=restart_failed_checks, api_response_ok=True
            ).successful,
            checks=restart_failed_checks,
            guardrail="Unknown data freshness and high lag reject recovery verification.",
            rollback_procedure=restart_policy.rollback,
        ),
    )


def build_all_reports(
    snapshot: ReliabilitySnapshot,
    rule_results: list[RuleResult],
    analysis: RootCauseAnalysis,
    now: datetime,
) -> ReportBundle:
    service = ReportingService()
    incident = IncidentView(
        id=DEMO_INCIDENT_ID,
        rule="consumer_lag",
        group=DEMO_GROUP,
        job_id=DEMO_JOB_ID,
        severity="warning",
        status="open",
        opened_at=now - timedelta(minutes=12),
        last_seen_at=now,
        resolved_at=None,
    )
    history: list[dict[str, object]] = [
        {"observed_at": (now - timedelta(minutes=12)).isoformat(), "transition": "opened"},
        {"observed_at": (now - timedelta(minutes=6)).isoformat(), "transition": "correlated"},
        {"observed_at": now.isoformat(), "transition": "unchanged"},
    ]
    run = InvestigationRun(
        id=DEMO_INVESTIGATION_ID,
        incident_id=DEMO_INCIDENT_ID,
        state="completed",
        question_sha256=uuid5(NAMESPACE_URL, "datapulse:demo:question").hex,
        intent=["pipeline", "kafka", "etl"],
        provider="offline",
        created_at=now - timedelta(minutes=2),
        finished_at=now - timedelta(minutes=1),
        configuration=InvestigationConfig().model_dump(mode="json"),
        report=InvestigationReport(
            investigation_id=DEMO_INVESTIGATION_ID,
            incident_id=DEMO_INCIDENT_ID,
            intent=["pipeline", "kafka", "etl"],
            state="completed",
            mode="offline",
            model=None,
            root_cause=analysis.assessment,
            analysis=analysis,
            evidence=[],
            findings=[],
            prioritized_finding_ids=[],
            hypotheses=[],
            limitations=["Simulated demo evidence bundle; not connected to live cluster."],
            tool_trace=["pipeline", "kafka", "etl"],
            input_tokens=0,
            output_tokens=0,
            usage_complete=True,
        ),
    )
    policy = POLICIES["retry_processing_job"]
    checks = build_recovery_checks(now, evidence_prefix="passed in bounded verification demo")
    action = RemediationAction(
        id=DEMO_ACTION_ID,
        incident_id=DEMO_INCIDENT_ID,
        investigation_id=DEMO_INVESTIGATION_ID,
        action="retry_processing_job",
        target="job",
        parameters={"job_id": str(DEMO_JOB_ID)},
        state="succeeded",
        created_by=OPERATOR_ACTOR_ID,
        created_at=now - timedelta(minutes=5),
        expires_at=now + timedelta(minutes=25),
        policy=policy,
        policy_digest="demo-policy-digest",
        approval=Approval(
            actor_id=APPROVER_ACTOR_ID,
            approved_at=now - timedelta(minutes=4),
            reason="Approved deterministic retry after completeness audit",
        ),
        execution=ExecutionResult(
            accepted=True,
            executed_at=now - timedelta(minutes=3),
            provider="simulation",
            message="Retry job execution accepted in simulation",
            rollback_procedure="none",
            api_response_ok=True,
        ),
        verification=RecoveryVerification(checked_at=now, checks=checks, api_response_ok=True),
        events=[
            ActionEventView(
                id=1,
                action_id=DEMO_ACTION_ID,
                occurred_at=now - timedelta(minutes=5),
                transition="proposed",
                actor_id=OPERATOR_ACTOR_ID,
                details={"action": "retry_processing_job"},
            ),
            ActionEventView(
                id=2,
                action_id=DEMO_ACTION_ID,
                occurred_at=now - timedelta(minutes=4),
                transition="approved",
                actor_id=APPROVER_ACTOR_ID,
                details={"reason": "Approved deterministic retry"},
            ),
            ActionEventView(
                id=3,
                action_id=DEMO_ACTION_ID,
                occurred_at=now - timedelta(minutes=1),
                transition="verification_succeeded",
                actor_id=APPROVER_ACTOR_ID,
                details={"checks_passed": 6},
            ),
        ],
    )
    documents = [
        service.pipeline_health_report(snapshot, rule_results),
        service.data_freshness_report(snapshot),
        service.data_quality_report(snapshot),
        service.incident_timeline_report(incident, history),
        service.root_cause_report(run),
        service.remediation_report(action),
        service.recovery_verification_report(action),
        service.cost_optimization_report(simulated_cost_snapshot(now)),
    ]
    return service.bundle(documents)


def collect_runtime_stats(request: Request) -> LiveStackStats:
    """Safely collect live database, consumer, and object-storage status from app state."""
    database = getattr(request.app.state, "database", None)
    consumer_query = getattr(request.app.state, "consumer_health", None)
    settings = getattr(request.app.state, "settings", None)
    injected_store = getattr(request.app.state, "object_store", None)
    object_configured = injected_store is not None or bool(
        settings is not None
        and settings.object_endpoint
        and settings.object_access_key
        and settings.object_secret_key
    )
    object_store = injected_store
    if object_store is None and object_configured and settings is not None:
        try:
            object_store = ObjectStore(settings)
        except Exception:
            object_store = None
    return collect_live_stack_stats(
        database,
        consumer_health=consumer_query,
        object_store=object_store,
        object_store_configured=object_configured,
    )
