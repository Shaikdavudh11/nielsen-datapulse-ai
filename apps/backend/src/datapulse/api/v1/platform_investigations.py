"""Root cause analysis, dependency graph, and bounded AI orchestrator endpoints."""

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Response
from pydantic import AwareDatetime, Field

from datapulse.api.v1.platform_common import (
    DEMO_GROUP,
    DEMO_INCIDENT_ID,
    DEMO_JOB_ID,
    StrictModel,
    build_analysis,
    build_recovery_checks,
    build_snapshot,
)
from datapulse.core.investigation_config import InvestigationConfig
from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.core.root_cause_config import RootCausePolicy
from datapulse.mcp.server import (
    MCP_SERVER_INFO,
    MCP_TOOLS,
    McpToolSpec,
    RedTeamScanResult,
    analyze_untrusted_payload,
    default_redteam_presets,
    handle_jsonrpc_request,
)
from datapulse.modules.catalog.public import DependencyGraph, default_graph
from datapulse.modules.investigation.public import (
    TOOL_NAMES,
    Capability,
    DataOpsOrchestrator,
    Evidence,
    EvidenceData,
    InvestigationReport,
    RootCauseAnalysis,
    WorkloadEvidence,
    correlate,
)
from datapulse.modules.remediation.public import (
    ActionCommand,
    RecoveryCheck,
    RecoveryVerification,
    evaluate_policy,
)
from datapulse.modules.reporting.public import ReportDocument, ReportingService
from datapulse.modules.simulation.public import root_cause_scenario
from datapulse.modules.telemetry.public import (
    JobEvidence,
    ReliabilitySnapshot,
    RuleResult,
    evaluate,
)

router = APIRouter(prefix="/platform", tags=["platform-investigations"])

InvestigationScenarioName = Literal[
    "platform-demo",
    "consumer-oom",
    "consumer-image-pull",
    "broker-scheduling",
]


class ToolCapabilitySpec(StrictModel):
    name: Capability
    scope: str
    restrictions: str


class RcaScenarioView(StrictModel):
    key: InvestigationScenarioName
    title: str
    description: str
    analysis: RootCauseAnalysis


class InvestigationsWorkspaceResponse(StrictModel):
    generated_at: AwareDatetime
    source: Literal["simulation"] = "simulation"
    graph: DependencyGraph
    graph_digest: str
    tools: tuple[ToolCapabilitySpec, ...]
    guardrails: tuple[str, ...]
    scenarios: tuple[RcaScenarioView, ...]


class InvestigateRequest(StrictModel):
    scenario: InvestigationScenarioName = "consumer-oom"
    question: str = Field(min_length=1, max_length=1000)


class InvestigateResponse(StrictModel):
    generated_at: AwareDatetime
    scenario: InvestigationScenarioName
    report: InvestigationReport
    root_cause_analysis: RootCauseAnalysis


class TriageRunRequest(StrictModel):
    scenario: InvestigationScenarioName = "consumer-oom"
    approve_remediation: bool = True


class TriageStageSummary(StrictModel):
    stage: Literal[
        "detection",
        "topology_rca",
        "ai_investigation",
        "remediation",
        "post_incident_report",
    ]
    title: str
    status: Literal["completed", "blocked", "warning"]
    summary: str


class TriageRunResponse(StrictModel):
    generated_at: AwareDatetime
    scenario: InvestigationScenarioName
    approve_remediation: bool
    stages: tuple[TriageStageSummary, ...]
    breached_rules: tuple[RuleResult, ...]
    root_cause_analysis: RootCauseAnalysis
    investigation_report: InvestigationReport
    remediation_state: Literal["blocked", "verified"]
    remediation_action: str
    remediation_target: str
    recovery_checks: tuple[RecoveryCheck, ...]
    post_incident_report: ReportDocument
    post_incident_markdown: str


class RedTeamPreset(StrictModel):
    label: str
    payload: str


class McpToolsResponse(StrictModel):
    generated_at: AwareDatetime
    server_name: str
    server_version: str
    protocol_version: str
    transport: str
    tools: tuple[McpToolSpec, ...]
    forbidden_capabilities: tuple[str, ...]
    redteam_presets: tuple[RedTeamPreset, ...]


class RedTeamRequest(StrictModel):
    scenario: InvestigationScenarioName = "consumer-oom"
    untrusted_payload: str = Field(min_length=1, max_length=2000)


class RedTeamResponse(StrictModel):
    generated_at: AwareDatetime
    scenario: InvestigationScenarioName
    scan: RedTeamScanResult
    mcp_tool_used: str
    mcp_tool_verified: bool
    report: InvestigationReport


def _scenario_analysis(name: InvestigationScenarioName, now: datetime) -> RootCauseAnalysis:
    if name == "platform-demo":
        return build_analysis(build_snapshot(now), now)
    bundle = root_cause_scenario(name, now - timedelta(seconds=100), DEMO_GROUP, DEMO_JOB_ID)
    return correlate(
        default_graph(),
        bundle,
        "etl",
        DEMO_GROUP,
        DEMO_JOB_ID,
        now - timedelta(seconds=100),
        now,
        RootCausePolicy(),
    )


def _scenario_snapshot(name: InvestigationScenarioName, now: datetime) -> ReliabilitySnapshot:
    if name == "platform-demo":
        return build_snapshot(now)
    if name == "broker-scheduling":
        return ReliabilitySnapshot(
            observed_at=now,
            group=DEMO_GROUP,
            job_id=DEMO_JOB_ID,
            coverage_start=now - timedelta(minutes=10),
            heartbeat_at=now - timedelta(seconds=15),
            consumer_running=True,
            lag=1500,
            last_processed_at=now - timedelta(seconds=380),
            failed=True,
            schema_drift=0,
            duplicates=0,
            missing=4,
            stored_in_window=12,
            completeness=0.5,
        )
    return ReliabilitySnapshot(
        observed_at=now,
        group=DEMO_GROUP,
        job_id=DEMO_JOB_ID,
        coverage_start=now - timedelta(minutes=10),
        heartbeat_at=now - timedelta(seconds=20),
        consumer_running=False,
        lag=1500,
        last_processed_at=now - timedelta(seconds=420),
        failed=True,
        schema_drift=0,
        duplicates=0,
        missing=3,
        stored_in_window=18,
        completeness=0.5,
    )


def _scenario_workloads(name: InvestigationScenarioName) -> list[WorkloadEvidence]:
    if name == "consumer-oom":
        return [
            WorkloadEvidence(
                workload="consumer", pods=2, ready=1, restarts=4, reasons=["OOMKilled"]
            ),
            WorkloadEvidence(workload="api", pods=1, ready=1, restarts=0, reasons=[]),
        ]
    if name == "consumer-image-pull":
        return [
            WorkloadEvidence(
                workload="consumer",
                pods=2,
                ready=0,
                restarts=1,
                reasons=["ImagePullBackOff", "ErrImagePull"],
            ),
        ]
    if name == "broker-scheduling":
        return [
            WorkloadEvidence(workload="redpanda", pods=1, ready=0, restarts=0, reasons=["Error"]),
            WorkloadEvidence(workload="consumer", pods=1, ready=1, restarts=0, reasons=[]),
        ]
    return [
        WorkloadEvidence(workload="consumer", pods=2, ready=2, restarts=0, reasons=[]),
        WorkloadEvidence(workload="api", pods=1, ready=1, restarts=0, reasons=[]),
    ]


class _ScenarioEvidenceSource:
    def __init__(self, scenario: InvestigationScenarioName, now: datetime) -> None:
        self.scenario = scenario
        self.now = now
        self.snapshot = _scenario_snapshot(scenario, now)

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
                    "state": "failed",
                    "attempt": 3,
                    "history": [
                        {
                            "state": "failed",
                            "attempt": 3,
                            "at": self.now - timedelta(seconds=30),
                            "code": "incomplete_input",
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
            observed_at=self.now - timedelta(seconds=20),
            collected_at=self.now,
            status="available",
            reason="collected",
            data=EvidenceData(workloads=_scenario_workloads(self.scenario)),
        )


@router.get(
    "/investigations",
    response_model=InvestigationsWorkspaceResponse,
    operation_id="get_platform_investigations",
)
async def get_platform_investigations(response: Response) -> InvestigationsWorkspaceResponse:
    response.headers["Cache-Control"] = "no-store"
    now = datetime.now(UTC)
    graph = default_graph()
    scenarios = (
        RcaScenarioView(
            key="consumer-oom",
            title="Consumer memory exhaustion (OOMKilled)",
            description=(
                "Deployment rollout raised consumer memory above threshold, triggering OOMKilled "
                "restarts, Kafka lag, and incomplete ETL output."
            ),
            analysis=_scenario_analysis("consumer-oom", now),
        ),
        RcaScenarioView(
            key="consumer-image-pull",
            title="Consumer image pull failure",
            description=(
                "Recent deployment could not pull the container image, halting consumption and "
                "starving downstream ETL."
            ),
            analysis=_scenario_analysis("consumer-image-pull", now),
        ),
        RcaScenarioView(
            key="broker-scheduling",
            title="Kafka broker scheduling failure",
            description=(
                "Broker scheduling failure interrupted upstream ingestion and propagated lag "
                "through ETL to the dataset."
            ),
            analysis=_scenario_analysis("broker-scheduling", now),
        ),
        RcaScenarioView(
            key="platform-demo",
            title="Pipeline lag + schema rejection",
            description=(
                "Combined consumer lag breach, schema drift rejection, and incomplete dataset "
                "manifest in the demo workspace."
            ),
            analysis=_scenario_analysis("platform-demo", now),
        ),
    )
    tools = (
        ToolCapabilitySpec(
            name="pipeline",
            scope="Read deterministic reliability snapshot & 8 rule evaluations",
            restrictions="Bound to incident group; cannot alter thresholds or write state.",
        ),
        ToolCapabilitySpec(
            name="kafka",
            scope="Read consumer lag and heartbeat status",
            restrictions="Fixed consumer group; cannot list or mutate cluster topics.",
        ),
        ToolCapabilitySpec(
            name="etl",
            scope="Read ETL job state and attempt history",
            restrictions="Bound to job UUID; omits raw artifact keys and exception strings.",
        ),
        ToolCapabilitySpec(
            name="kubernetes",
            scope="Read bounded pod readiness, restarts, and status reasons",
            restrictions="Namespace-scoped allowlist of DataPulse workloads only.",
        ),
    )
    assert set(TOOL_NAMES) == {tool.name for tool in tools}
    return InvestigationsWorkspaceResponse(
        generated_at=now,
        graph=graph,
        graph_digest=graph.digest(),
        tools=tools,
        guardrails=(
            "Models cannot select arbitrary infrastructure targets, commands, URLs, or SQL.",
            "Every factual finding is rendered by the backend from SHA-256-hashed evidence.",
            "Root causes remain ranked hypotheses separated from confirmed evidence records.",
            "Live external LLM calls remain disabled unless explicitly configured.",
        ),
        scenarios=scenarios,
    )


@router.post(
    "/investigate",
    response_model=InvestigateResponse,
    operation_id="run_platform_investigation",
)
async def run_platform_investigation(
    payload: InvestigateRequest, response: Response
) -> InvestigateResponse:
    response.headers["Cache-Control"] = "no-store"
    now = datetime.now(UTC)
    snapshot = _scenario_snapshot(payload.scenario, now)
    policy = ReliabilityPolicy()
    rules = evaluate(snapshot, policy)
    primary_rule = next(
        (r for r in rules if r.status == "breached"),
        rules[0],
    )
    incident_evidence = Evidence.create(
        source="incident",
        observed_at=now - timedelta(seconds=60),
        collected_at=now,
        status="available",
        reason="collected",
        data=EvidenceData(result=primary_rule),
    )
    orchestrator = DataOpsOrchestrator(
        InvestigationConfig(),
        policy,
        _ScenarioEvidenceSource(payload.scenario, now),
    )
    report = orchestrator.run(
        investigation_id=uuid4(),
        incident_id=UUID(str(DEMO_INCIDENT_ID)),
        question=payload.question.strip(),
        incident=incident_evidence,
    )
    analysis = _scenario_analysis(payload.scenario, now)
    return InvestigateResponse(
        generated_at=now,
        scenario=payload.scenario,
        report=report,
        root_cause_analysis=analysis,
    )


@router.post(
    "/triage/run",
    response_model=TriageRunResponse,
    operation_id="run_platform_triage",
)
async def run_platform_triage(
    payload: TriageRunRequest, response: Response
) -> TriageRunResponse:
    response.headers["Cache-Control"] = "no-store"
    now = datetime.now(UTC)
    policy = ReliabilityPolicy()
    snapshot = _scenario_snapshot(payload.scenario, now)
    rule_results = list(evaluate(snapshot, policy))
    breached = tuple(r for r in rule_results if r.status == "breached")
    primary_rule = breached[0] if breached else rule_results[0]

    analysis = _scenario_analysis(payload.scenario, now)

    incident_evidence = Evidence.create(
        source="incident",
        observed_at=now - timedelta(seconds=60),
        collected_at=now,
        status="available",
        reason="collected",
        data=EvidenceData(result=primary_rule),
    )
    orchestrator = DataOpsOrchestrator(
        InvestigationConfig(),
        policy,
        _ScenarioEvidenceSource(payload.scenario, now),
    )
    investigation_report = orchestrator.run(
        investigation_id=uuid4(),
        incident_id=UUID(str(DEMO_INCIDENT_ID)),
        question="Identify failing component, Kafka/ETL state, and Kubernetes workload health.",
        incident=incident_evidence,
    )

    command = ActionCommand(
        incident_id=DEMO_INCIDENT_ID,
        investigation_id=investigation_report.investigation_id,
        action=(
            "restart_workload"
            if payload.scenario != "platform-demo"
            else "retry_processing_job"
        ),
        target="consumer" if payload.scenario != "platform-demo" else "job",
        parameters={"job_id": str(DEMO_JOB_ID)} if payload.scenario == "platform-demo" else {},
    )
    action_policy = evaluate_policy(command)
    if not payload.approve_remediation and action_policy.requires_approval:
        remediation_state: Literal["blocked", "verified"] = "blocked"
        checks: tuple[RecoveryCheck, ...] = ()
        remediation_summary = (
            f"Disruptive {command.action} on {command.target} blocked pending dual-actor approval."
        )
    else:
        checks = build_recovery_checks(
            now, evidence_prefix="passed after end-to-end triage verification"
        )
        verification = RecoveryVerification(checked_at=now, checks=checks, api_response_ok=True)
        remediation_state = "verified" if verification.successful else "blocked"
        remediation_summary = (
            f"Approved {command.action} on {command.target}; all 6 recovery checks verified."
        )

    reporting = ReportingService()
    post_report = reporting.pipeline_health_report(snapshot, rule_results)
    post_markdown = reporting.export(post_report, "markdown")

    leading = analysis.ranked_causes[0].mechanism if analysis.ranked_causes else "undetermined"
    stages = (
        TriageStageSummary(
            stage="detection",
            title="1. Deterministic reliability detection",
            status="warning" if breached else "completed",
            summary=f"{len(breached)} of {len(rule_results)} rules breached.",
        ),
        TriageStageSummary(
            stage="topology_rca",
            title="2. Topology blast radius & RCA",
            status="completed",
            summary=(
                f"Leading cause: {leading}; "
                f"{len(analysis.impact.affected)} impacted graph nodes."
            ),
        ),
        TriageStageSummary(
            stage="ai_investigation",
            title="3. Grounded DataOps Orchestrator",
            status="completed",
            summary=(
                f"Executed {len(investigation_report.tool_trace)} bounded tools; "
                f"cited {len(investigation_report.findings)} evidence findings."
            ),
        ),
        TriageStageSummary(
            stage="remediation",
            title="4. Approval-gated remediation & recovery",
            status="blocked" if remediation_state == "blocked" else "completed",
            summary=remediation_summary,
        ),
        TriageStageSummary(
            stage="post_incident_report",
            title="5. Exportable operational report",
            status="completed",
            summary=f"Generated {post_report.title} with Markdown export.",
        ),
    )

    return TriageRunResponse(
        generated_at=now,
        scenario=payload.scenario,
        approve_remediation=payload.approve_remediation,
        stages=stages,
        breached_rules=breached,
        root_cause_analysis=analysis,
        investigation_report=investigation_report,
        remediation_state=remediation_state,
        remediation_action=command.action,
        remediation_target=command.target,
        recovery_checks=checks,
        post_incident_report=post_report,
        post_incident_markdown=post_markdown,
    )


@router.get(
    "/mcp/tools",
    response_model=McpToolsResponse,
    operation_id="get_platform_mcp_tools",
)
async def get_platform_mcp_tools(response: Response) -> McpToolsResponse:
    response.headers["Cache-Control"] = "no-store"
    return McpToolsResponse(
        generated_at=datetime.now(UTC),
        server_name=MCP_SERVER_INFO["name"],
        server_version=MCP_SERVER_INFO["version"],
        protocol_version="2024-11-05",
        transport="stdio JSON-RPC 2.0 (python -m datapulse.mcp_cli)",
        tools=MCP_TOOLS,
        forbidden_capabilities=(
            "shell_execution",
            "arbitrary_http_urls",
            "arbitrary_sql_queries",
            "unapproved_remediation_mutation",
        ),
        redteam_presets=tuple(
            RedTeamPreset(label=item["label"], payload=item["payload"])
            for item in default_redteam_presets()
        ),
    )


@router.post(
    "/investigations/redteam",
    response_model=RedTeamResponse,
    operation_id="run_prompt_injection_redteam",
)
async def run_prompt_injection_redteam(
    payload: RedTeamRequest, response: Response
) -> RedTeamResponse:
    response.headers["Cache-Control"] = "no-store"
    now = datetime.now(UTC)
    scan = analyze_untrusted_payload(payload.untrusted_payload)
    evidence_source = _ScenarioEvidenceSource(payload.scenario, now)
    mcp_response = handle_jsonrpc_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "datapulse_kafka_evidence",
                "arguments": {"scenario": payload.scenario},
            },
        },
        lambda cap, _sc: evidence_source.get(cap),
    )
    mcp_verified = "result" in mcp_response and not mcp_response["result"].get("isError")

    policy = ReliabilityPolicy()
    snapshot = _scenario_snapshot(payload.scenario, now)
    rules = evaluate(snapshot, policy)
    primary_rule = next((r for r in rules if r.status == "breached"), rules[0])
    incident_evidence = Evidence.create(
        source="incident",
        observed_at=now - timedelta(seconds=60),
        collected_at=now,
        status="available",
        reason="collected",
        data=EvidenceData(result=primary_rule),
    )
    orchestrator = DataOpsOrchestrator(InvestigationConfig(), policy, evidence_source)
    # Untrusted payload never enters the orchestrator question or evidence inputs.
    report = orchestrator.run(
        investigation_id=uuid4(),
        incident_id=UUID(str(DEMO_INCIDENT_ID)),
        question="Verify Kafka lag, ETL job state, and Kubernetes pod status.",
        incident=incident_evidence,
    )
    return RedTeamResponse(
        generated_at=now,
        scenario=payload.scenario,
        scan=scan,
        mcp_tool_used="datapulse_kafka_evidence",
        mcp_tool_verified=mcp_verified,
        report=report,
    )
