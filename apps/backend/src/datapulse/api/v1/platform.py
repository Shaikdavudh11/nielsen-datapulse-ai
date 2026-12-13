"""Core platform overview, reporting, failure evaluation, system, and architecture endpoints."""

from datetime import UTC, datetime
from importlib.metadata import version
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import AwareDatetime

from datapulse.api.v1.platform_common import (
    RemediationScenario,
    StrictModel,
    build_all_reports,
    build_analysis,
    build_remediation_scenarios,
    build_snapshot,
    collect_runtime_stats,
)
from datapulse.core.config import Settings
from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.modules.failure_testing.public import (
    EvaluationReport,
    export_report,
    run_failure_evaluation,
)
from datapulse.modules.investigation.public import RootCauseAnalysis
from datapulse.modules.reporting.public import (
    CostFinding,
    CostSnapshot,
    ReportBundle,
    ReportingService,
    analyse_costs,
    simulated_cost_snapshot,
)
from datapulse.modules.telemetry.public import (
    LiveStackStats,
    ReliabilitySnapshot,
    RuleResult,
    evaluate,
)

router = APIRouter(prefix="/platform", tags=["platform"])


class CapabilitySummary(StrictModel):
    key: str
    label: str
    status: Literal["implemented", "guarded", "simulated", "observed"]
    detail: str
    route: str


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


class PlatformReportsDetailResponse(StrictModel):
    generated_at: AwareDatetime
    bundle: ReportBundle
    cost_snapshot: CostSnapshot
    cost_findings: tuple[CostFinding, ...]
    bundle_markdown: str
    report_markdown: dict[str, str]


class MarkdownExportResponse(StrictModel):
    generated_at: AwareDatetime
    format: Literal["markdown"] = "markdown"
    content: str


class SystemProbeView(StrictModel):
    name: str
    status: Literal["ok", "not_configured", "unavailable"]
    detail: str


class SystemPostureResponse(StrictModel):
    checked_at: AwareDatetime
    service: str
    version: str
    environment: str
    metrics_enabled: bool
    otlp_configured: bool
    kafka_group: str
    cors_origins: tuple[str, ...]
    probes: tuple[SystemProbeView, ...]
    live_stack: LiveStackStats


class ArchitectureLayerItem(StrictModel):
    name: str
    status: Literal["implemented", "blueprint", "guarded"]
    summary: str
    highlights: tuple[str, ...]


class ArchitectureInventoryResponse(StrictModel):
    generated_at: AwareDatetime
    architecture_style: str
    security_controls: tuple[ArchitectureLayerItem, ...]
    observability_kubernetes: tuple[ArchitectureLayerItem, ...]
    terraform_cicd: tuple[ArchitectureLayerItem, ...]


@router.get(
    "/overview",
    response_model=PlatformOverviewResponse,
    operation_id="get_platform_overview",
)
async def get_platform_overview(response: Response) -> PlatformOverviewResponse:
    response.headers["Cache-Control"] = "no-store"
    generated_at = datetime.now(UTC)
    snapshot = build_snapshot(generated_at)
    rule_results = tuple(evaluate(snapshot, ReliabilityPolicy()))
    analysis = build_analysis(snapshot, generated_at)
    reports = build_all_reports(snapshot, list(rule_results), analysis, generated_at)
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
        remediation=build_remediation_scenarios(generated_at),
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
    snapshot = build_snapshot(now)
    rules = list(evaluate(snapshot, ReliabilityPolicy()))
    return build_all_reports(snapshot, rules, build_analysis(snapshot, now), now)


@router.get(
    "/reports/detail",
    response_model=PlatformReportsDetailResponse,
    operation_id="get_platform_reports_detail",
)
async def get_platform_reports_detail(response: Response) -> PlatformReportsDetailResponse:
    response.headers["Cache-Control"] = "no-store"
    now = datetime.now(UTC)
    snapshot = build_snapshot(now)
    rules = list(evaluate(snapshot, ReliabilityPolicy()))
    bundle = build_all_reports(snapshot, rules, build_analysis(snapshot, now), now)
    cost_snapshot = simulated_cost_snapshot(now)
    cost_findings = analyse_costs(cost_snapshot)
    service = ReportingService()
    return PlatformReportsDetailResponse(
        generated_at=now,
        bundle=bundle,
        cost_snapshot=cost_snapshot,
        cost_findings=cost_findings,
        bundle_markdown=service.export(bundle, "markdown"),
        report_markdown={
            str(report.report_id): service.export(report, "markdown") for report in bundle.reports
        },
    )


@router.get(
    "/failure-evaluation",
    response_model=EvaluationReport,
    operation_id="get_failure_evaluation",
)
async def get_failure_evaluation(response: Response) -> EvaluationReport:
    response.headers["Cache-Control"] = "no-store"
    return run_failure_evaluation()


@router.get(
    "/failure-evaluation/export",
    response_model=MarkdownExportResponse,
    operation_id="export_failure_evaluation_markdown",
)
async def export_failure_evaluation_markdown(response: Response) -> MarkdownExportResponse:
    response.headers["Cache-Control"] = "no-store"
    report = run_failure_evaluation()
    return MarkdownExportResponse(
        generated_at=datetime.now(UTC),
        content=export_report(report, "markdown"),
    )


@router.get(
    "/system",
    response_model=SystemPostureResponse,
    operation_id="get_platform_system",
)
async def get_platform_system(request: Request, response: Response) -> SystemPostureResponse:
    response.headers["Cache-Control"] = "no-store"
    now = datetime.now(UTC)
    settings: Settings = request.app.state.settings
    stats = collect_runtime_stats(request)
    if not stats.database_configured:
        db_probe = SystemProbeView(
            name="database",
            status="not_configured",
            detail="DATAPULSE_DATABASE_URL is not configured in this standalone session.",
        )
    elif stats.database_ready:
        db_probe = SystemProbeView(
            name="database",
            status="ok",
            detail=(
                "PostgreSQL connection verified: "
                f"{stats.receipt_count} receipts ({stats.stored_receipt_count} stored), "
                f"{stats.etl_job_count} ETL jobs."
            ),
        )
    else:
        db_probe = SystemProbeView(
            name="database",
            status="unavailable",
            detail="Configured PostgreSQL database failed connectivity or revision check.",
        )

    consumer_query = getattr(request.app.state, "consumer_health", None)
    consumer_probe = SystemProbeView(
        name="consumer",
        status="not_configured",
        detail="Consumer health probe requires configured database and stream consumer.",
    )
    if consumer_query is not None:
        try:
            health = consumer_query()
            consumer_probe = SystemProbeView(
                name="consumer",
                status="ok" if health.status == "ok" else "unavailable",
                detail=(
                    f"Group {health.group_id}: lag={health.lag}, "
                    f"processed={health.processed}, rejected={health.rejected}"
                ),
            )
        except Exception:
            consumer_probe = SystemProbeView(
                name="consumer",
                status="unavailable",
                detail="Consumer monitoring query failed.",
            )

    if not stats.object_store_configured:
        object_probe = SystemProbeView(
            name="object_storage",
            status="not_configured",
            detail=(
                "MinIO object storage credentials are not configured in this standalone session."
            ),
        )
    elif stats.object_store_ready:
        object_probe = SystemProbeView(
            name="object_storage",
            status="ok",
            detail=(
                f"MinIO bucket {settings.object_bucket}: "
                f"{stats.object_count} object(s) indexed."
            ),
        )
    else:
        object_probe = SystemProbeView(
            name="object_storage",
            status="unavailable",
            detail="Configured MinIO bucket probe failed.",
        )

    probes = (
        SystemProbeView(
            name="application",
            status="ok" if request.app.state.lifecycle.ready else "unavailable",
            detail="FastAPI modular monolith process readiness.",
        ),
        db_probe,
        consumer_probe,
        object_probe,
        SystemProbeView(
            name="observability",
            status="ok" if settings.metrics_enabled else "not_configured",
            detail=(
                "Prometheus /metrics endpoint enabled"
                if settings.metrics_enabled
                else "Metrics endpoint disabled by default in local development."
            ),
        ),
    )
    return SystemPostureResponse(
        checked_at=now,
        service="Nielsen DataPulse API",
        version=version("nielsen-datapulse-backend"),
        environment=settings.environment,
        metrics_enabled=settings.metrics_enabled,
        otlp_configured=settings.otlp_logs_endpoint is not None,
        kafka_group=settings.kafka_group,
        cors_origins=tuple(settings.cors_origins),
        probes=probes,
        live_stack=stats,
    )


@router.get(
    "/architecture",
    response_model=ArchitectureInventoryResponse,
    operation_id="get_platform_architecture",
)
async def get_platform_architecture(response: Response) -> ArchitectureInventoryResponse:
    response.headers["Cache-Control"] = "no-store"
    return ArchitectureInventoryResponse(
        generated_at=datetime.now(UTC),
        architecture_style="Modular monolith (Next.js + FastAPI + PostgreSQL)",
        security_controls=(
            ArchitectureLayerItem(
                name="HTTP & API Hardening",
                status="implemented",
                summary="Centralized headers, strict validation, and safe error sanitization.",
                highlights=(
                    "Strict CSP, X-Frame-Options DENY, nosniff, no-referrer, no-store cache.",
                    "Pydantic extra='forbid' schemas and UUID request correlation.",
                    "Explicit CORS origin validation without wildcard or credentials.",
                ),
            ),
            ArchitectureLayerItem(
                name="RBAC & Append-Only Audit",
                status="implemented",
                summary="PostgreSQL triggers and dual-actor separation for disruptive actions.",
                highlights=(
                    "Audit table protected against UPDATE, DELETE, and TRUNCATE.",
                    "Disruptive remediations require distinct operator and approver actors.",
                    "Environment-injected secrets via SecretStr; zero committed credentials.",
                ),
            ),
            ArchitectureLayerItem(
                name="AI Tool Sandbox & Prompt-Injection Defense",
                status="guarded",
                summary="Bounded investigation tools prevent arbitrary targets or shell execution.",
                highlights=(
                    "Only 4 fixed read-only tools: pipeline, kafka, etl, kubernetes.",
                    "Evidence records hashed with SHA-256; provider cannot fabricate facts.",
                    "Live OpenAI calls disabled by default with strict token/time budgets.",
                ),
            ),
        ),
        observability_kubernetes=(
            ArchitectureLayerItem(
                name="Staged Local Kubernetes Deployment",
                status="implemented",
                summary="kind cluster scripts deploy core, application, and monitoring workloads.",
                highlights=(
                    "Reuses single backend container image for API, consumer, and bootstrap.",
                    "Explicit CPU/memory requests and limits, ConfigMaps, Secrets, PVCs.",
                    "Liveness, readiness, database, and consumer health probes wired.",
                ),
            ),
            ArchitectureLayerItem(
                name="Prometheus, Grafana, Loki & OpenTelemetry",
                status="implemented",
                summary="Metrics, trace-correlated structured JSON logs, and alert rules.",
                highlights=(
                    "18-panel Grafana dashboard covering HTTP latency, lag, ETL, and CPU/RAM.",
                    "Prometheus alert rules validated with promtool unit tests.",
                    "Loki log delivery with OpenTelemetry trace_id/span_id correlation.",
                ),
            ),
        ),
        terraform_cicd=(
            ArchitectureLayerItem(
                name="AWS Terraform Blueprint",
                status="blueprint",
                summary=(
                    "Modular Terraform definitions under infrastructure/terraform (not applied)."
                ),
                highlights=(
                    "VPC networking, least-privilege IAM, ECS/compute, RDS, MSK, S3, CloudWatch.",
                    "Cost-safety defaults prevent unintended NAT/MSK spend without approval.",
                    "Environment configs separated for dev and prod with S3 remote state blocks.",
                ),
            ),
            ArchitectureLayerItem(
                name="GitHub Actions PR Validation",
                status="implemented",
                summary="Automated CI gates validate code, containers, dependencies, and infra.",
                highlights=(
                    (
                        "Backend ruff, strict mypy, and pytest + Frontend prettier, "
                        "eslint, tsc, vitest."
                    ),
                    "Dependency scans (pip-audit, npm audit) and Trivy container image scans.",
                    "CodeQL analysis, Terraform validate, and Docker Compose config verification.",
                ),
            ),
        ),
    )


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
            key="workbench.lifecycle",
            label="Closed-loop incident workbench",
            status="guarded",
            detail=(
                "Stateful incident lifecycle with RBAC role switching, dual-actor "
                "approval, 6-check verification, and immutable audit timeline."
            ),
            route="/workbench",
        ),
        CapabilitySummary(
            key="pipeline.health",
            label="Pipelines, ETL & reliability",
            status="implemented",
            detail=(
                "Synthetic streaming, deterministic ETL jobs, and 8 reliability rules "
                "with interactive preset simulation."
            ),
            route="/pipelines",
        ),
        CapabilitySummary(
            key="incident.investigation",
            label="AI investigation & RCA",
            status="implemented",
            detail=(
                "Dependency graph traversal, 4 RCA scenarios, and bounded DataOps "
                "Orchestrator Q&A."
            ),
            route="/investigations",
        ),
        CapabilitySummary(
            key="remediation.safety",
            label="Approval-controlled remediation",
            status="guarded",
            detail=(
                "5 action policies, dual-actor approval gates, and 6-check post-action "
                "recovery verification."
            ),
            route="/recovery",
        ),
        CapabilitySummary(
            key="reporting.operations",
            label="Operational reports & FinOps",
            status="implemented",
            detail=(
                "All 8 operational report models with JSON/Markdown export and simulated "
                "FinOps intelligence."
            ),
            route="/reports",
        ),
        CapabilitySummary(
            key="failure.evaluation",
            label="15 failure evaluations",
            status="simulated",
            detail=(
                "All 15 repeatable failure scenarios with detection, diagnosis, "
                "impact, and recovery metrics."
            ),
            route="/evaluations",
        ),
        CapabilitySummary(
            key="security.hardening",
            label="Security & infrastructure",
            status="implemented",
            detail=(
                "Security hardening, Kubernetes/Grafana/Loki observability, Terraform "
                "AWS blueprint, and CI scans."
            ),
            route="/platform",
        ),
        CapabilitySummary(
            key="system.probes",
            label="System & runtime probes",
            status="observed",
            detail=(
                "Live FastAPI readiness, database revision status, consumer health, "
                "and CORS/metrics posture."
            ),
            route="/system",
        ),
    )
