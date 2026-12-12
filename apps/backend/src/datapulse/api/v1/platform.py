from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.core.root_cause_config import RootCausePolicy
from datapulse.modules.catalog.public import default_graph
from datapulse.modules.failure_testing.public import EvaluationReport, run_failure_evaluation
from datapulse.modules.investigation.public import RootCauseAnalysis, correlate
from datapulse.modules.remediation.public import (
    ActionCommand,
    RecoveryCheck,
    RecoveryVerification,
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
    ReliabilitySnapshot,
    RuleResult,
    Signal,
    SignalBundle,
    evaluate,
)

router = APIRouter(prefix="/platform", tags=["platform"])

DEMO_GROUP = "platform-demo"
DEMO_JOB_ID = UUID("00000000-0000-0000-0000-000000000777")
DEMO_INCIDENT_ID = UUID("00000000-0000-0000-0000-000000000111")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class CapabilitySummary(StrictModel):
    key: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9_.:-]+$")
    label: str = Field(min_length=1, max_length=120)
    status: Literal["implemented", "guarded", "simulated", "observed"]
    detail: str = Field(min_length=1, max_length=280)


class PipelineSummary(StrictModel):
    group: str
    observed_at: AwareDatetime
    status: Literal["healthy", "degraded", "unknown"]
    consumer_running: bool
    consumer_lag: int | None
    freshness_seconds: float | None
    completeness: float | None
    stored_in_window: int | None
    rule_results: tuple[RuleResult, ...]


class IncidentSummary(StrictModel):
    open_count: int
    critical_count: int
    warning_count: int
    rules: tuple[str, ...]
    downstream_components: tuple[str, ...]
    analysis: RootCauseAnalysis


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


class ReportSummary(StrictModel):
    generated_at: AwareDatetime
    report_count: int
    report_titles: tuple[str, ...]
    simulated_finops: bool
    cost_summary: str


class FailureEvaluationSummary(StrictModel):
    generated_at: AwareDatetime
    scenario_count: int
    detected_count: int
    diagnosis_accuracy_rate: float
    downstream_impact_accuracy_rate: float
    remediation_success_count: int
    recovery_verified_count: int
    false_positives_total: int
    scenarios: tuple[str, ...]


class PlatformOverviewResponse(StrictModel):
    generated_at: AwareDatetime
    source: Literal["demo"]
    disclosure: str
    capabilities: tuple[CapabilitySummary, ...]
    pipeline: PipelineSummary
    incidents: IncidentSummary
    remediation: tuple[RemediationScenario, ...]
    reports: ReportSummary
    failure_evaluation: FailureEvaluationSummary


@router.get(
    "/overview",
    response_model=PlatformOverviewResponse,
    operation_id="get_platform_overview",
)
async def get_platform_overview(response: Response) -> PlatformOverviewResponse:
    response.headers["Cache-Control"] = "no-store"
    generated_at = datetime.now(UTC)
    snapshot = _snapshot(generated_at)
    rule_results = tuple(evaluate(snapshot, ReliabilityPolicy()))
    analysis = _analysis(snapshot, generated_at)
    reports = _reports(snapshot, list(rule_results), generated_at)
    failure = run_failure_evaluation()
    return PlatformOverviewResponse(
        generated_at=generated_at,
        source="demo",
        disclosure=(
            "Overview uses deterministic local demo evidence and simulated FinOps data; "
            "it is not connected to Nielsen private infrastructure or actual AWS bills."
        ),
        capabilities=_capabilities(),
        pipeline=_pipeline(snapshot, rule_results),
        incidents=_incidents(rule_results, analysis),
        remediation=_remediation(generated_at),
        reports=_report_summary(reports),
        failure_evaluation=_failure_summary(failure),
    )


@router.get(
    "/reports",
    response_model=ReportBundle,
    operation_id="get_platform_reports",
)
async def get_platform_reports(response: Response) -> ReportBundle:
    response.headers["Cache-Control"] = "no-store"
    now = datetime.now(UTC)
    snapshot = _snapshot(now)
    return _reports(snapshot, list(evaluate(snapshot, ReliabilityPolicy())), now)


@router.get(
    "/failure-evaluation",
    response_model=EvaluationReport,
    operation_id="get_failure_evaluation",
)
async def get_failure_evaluation(response: Response) -> EvaluationReport:
    response.headers["Cache-Control"] = "no-store"
    return run_failure_evaluation()


def _snapshot(now: datetime) -> ReliabilitySnapshot:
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


def _analysis(snapshot: ReliabilitySnapshot, now: datetime) -> RootCauseAnalysis:
    bundle = SignalBundle(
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
    return correlate(
        default_graph(),
        bundle,
        "consumer",
        DEMO_GROUP,
        DEMO_JOB_ID,
        now - timedelta(seconds=180),
        now,
        RootCausePolicy(),
    )


def _reports(
    snapshot: ReliabilitySnapshot, rule_results: list[RuleResult], now: datetime
) -> ReportBundle:
    service = ReportingService()
    documents = [
        service.pipeline_health_report(snapshot, rule_results),
        service.data_freshness_report(snapshot),
        service.data_quality_report(snapshot),
        service.cost_optimization_report(simulated_cost_snapshot(now)),
    ]
    return service.bundle(documents)


def _pipeline(
    snapshot: ReliabilitySnapshot, rule_results: tuple[RuleResult, ...]
) -> PipelineSummary:
    breached = [result for result in rule_results if result.status == "breached"]
    unknown = [result for result in rule_results if result.status == "unknown"]
    freshness = (
        (snapshot.observed_at - snapshot.last_processed_at).total_seconds()
        if snapshot.last_processed_at
        else None
    )
    return PipelineSummary(
        group=snapshot.group,
        observed_at=snapshot.observed_at,
        status="degraded" if breached else ("unknown" if unknown else "healthy"),
        consumer_running=snapshot.consumer_running,
        consumer_lag=snapshot.lag,
        freshness_seconds=freshness,
        completeness=snapshot.completeness,
        stored_in_window=snapshot.stored_in_window,
        rule_results=rule_results,
    )


def _incidents(
    rule_results: tuple[RuleResult, ...], analysis: RootCauseAnalysis
) -> IncidentSummary:
    breached = [result for result in rule_results if result.status == "breached"]
    critical = [
        result
        for result in breached
        if result.rule
        in {"etl_failure", "schema_drift", "missing_records", "dataset_completeness"}
    ]
    return IncidentSummary(
        open_count=len(breached),
        critical_count=len(critical),
        warning_count=len(breached) - len(critical),
        rules=tuple(result.rule for result in breached),
        downstream_components=tuple(node.component for node in analysis.impact.affected),
        analysis=analysis,
    )


def _remediation(now: datetime) -> tuple[RemediationScenario, ...]:
    approved_command = ActionCommand(
        incident_id=DEMO_INCIDENT_ID,
        action="retry_processing_job",
        target="job",
        parameters={"job_id": str(DEMO_JOB_ID), "attempt": 2},
    )
    disruptive_command = ActionCommand(
        incident_id=DEMO_INCIDENT_ID,
        action="restart_workload",
        target="consumer",
    )
    approved_policy = evaluate_policy(approved_command)
    disruptive_policy = evaluate_policy(disruptive_command)
    healthy_checks = tuple(
        RecoveryCheck(
            name=name,
            status="healthy",
            observed_at=now,
            evidence=f"{name} check passed after bounded demo action",
        )
        for name in (
            "pipeline_health",
            "consumer_lag",
            "data_freshness",
            "processing_success",
            "data_completeness",
            "downstream_health",
        )
    )
    failed_checks = tuple(
        RecoveryCheck(
            name=name,
            status="unhealthy" if name in {"consumer_lag", "downstream_health"} else "healthy",
            observed_at=now,
            evidence=f"{name} check collected after failed demo action",
        )
        for name in (
            "pipeline_health",
            "consumer_lag",
            "data_freshness",
            "processing_success",
            "data_completeness",
            "downstream_health",
        )
    )
    healthy_verification = RecoveryVerification(
        checked_at=now,
        checks=healthy_checks,
        api_response_ok=True,
    )
    failed_verification = RecoveryVerification(
        checked_at=now,
        checks=failed_checks,
        api_response_ok=True,
    )
    return (
        RemediationScenario(
            name="Approved retry with verified recovery",
            state="verified",
            action=approved_command.action,
            target=approved_command.target,
            requires_approval=approved_policy.requires_approval,
            disruptive=approved_policy.disruptive,
            api_response_ok=True,
            recovery_verified=healthy_verification.successful,
            checks=healthy_verification.checks,
            guardrail="Action is non-disruptive and still verified through all recovery checks.",
        ),
        RemediationScenario(
            name="Disruptive restart blocked without approval",
            state="blocked",
            action=disruptive_command.action,
            target=disruptive_command.target,
            requires_approval=disruptive_policy.requires_approval,
            disruptive=disruptive_policy.disruptive,
            api_response_ok=False,
            recovery_verified=False,
            checks=(),
            guardrail="Disruptive actions require human approval before execution.",
        ),
        RemediationScenario(
            name="API accepted but recovery not verified",
            state="verification_failed",
            action="scale_workload",
            target="consumer",
            requires_approval=True,
            disruptive=True,
            api_response_ok=True,
            recovery_verified=failed_verification.successful,
            checks=failed_verification.checks,
            guardrail="API success alone is insufficient when recovery checks remain unhealthy.",
        ),
    )


def _report_summary(bundle: ReportBundle) -> ReportSummary:
    cost = next(report for report in bundle.reports if report.kind == "cost_optimization")
    return ReportSummary(
        generated_at=bundle.generated_at,
        report_count=len(bundle.reports),
        report_titles=tuple(report.title for report in bundle.reports),
        simulated_finops=cost.simulated,
        cost_summary=cost.summary,
    )


def _failure_summary(report: EvaluationReport) -> FailureEvaluationSummary:
    return FailureEvaluationSummary(
        generated_at=report.generated_at,
        scenario_count=int(report.summary["scenario_count"]),
        detected_count=int(report.summary["detected_count"]),
        diagnosis_accuracy_rate=float(report.summary["diagnosis_accuracy_rate"]),
        downstream_impact_accuracy_rate=float(
            report.summary["downstream_impact_accuracy_rate"]
        ),
        remediation_success_count=int(report.summary["remediation_success_count"]),
        recovery_verified_count=int(report.summary["recovery_verified_count"]),
        false_positives_total=int(report.summary["false_positives_total"]),
        scenarios=tuple(scenario.title for scenario in report.scenarios),
    )


def _capabilities() -> tuple[CapabilitySummary, ...]:
    return (
        CapabilitySummary(
            key="pipeline.health",
            label="Pipeline health",
            status="implemented",
            detail=(
                "Deterministic reliability rules evaluate freshness, lag, "
                "throughput and quality."
            ),
        ),
        CapabilitySummary(
            key="incident.investigation",
            label="Incident investigation",
            status="implemented",
            detail="Root-cause analysis ranks evidence-backed causes and downstream impact.",
        ),
        CapabilitySummary(
            key="remediation.safety",
            label="Approval-controlled remediation",
            status="guarded",
            detail=(
                "Disruptive actions remain blocked unless required permissions "
                "and approval exist."
            ),
        ),
        CapabilitySummary(
            key="reporting.operations",
            label="Operational reports",
            status="implemented",
            detail=(
                "Pipeline, freshness, quality, remediation and recovery report "
                "models are exportable."
            ),
        ),
        CapabilitySummary(
            key="finops.costs",
            label="FinOps intelligence",
            status="simulated",
            detail=(
                "Cost optimisation uses simulated estimates only and never "
                "claims actual AWS bills."
            ),
        ),
        CapabilitySummary(
            key="failure.evaluation",
            label="Failure evaluation",
            status="simulated",
            detail=(
                "Fifteen repeatable failure scenarios measure detection, "
                "diagnosis and recovery."
            ),
        ),
        CapabilitySummary(
            key="security.hardening",
            label="Security hardening",
            status="implemented",
            detail=(
                "RBAC, audit logging, bounded tools and prompt-injection "
                "controls are documented."
            ),
        ),
        CapabilitySummary(
            key="automation.cicd",
            label="Infrastructure automation",
            status="implemented",
            detail="Terraform, Docker and pull-request validation workflows are represented.",
        ),
    )
