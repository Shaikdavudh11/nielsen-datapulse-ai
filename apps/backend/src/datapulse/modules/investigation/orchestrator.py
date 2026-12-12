"""DataOps Orchestrator: fixed tools, bounded provider assistance and grounded output."""

from collections.abc import Callable
from datetime import UTC, datetime
from time import monotonic
from typing import Any, Literal, Protocol
from uuid import UUID

from datapulse.core.investigation_config import InvestigationConfig
from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.modules.investigation.contracts import (
    TOOL_NAMES,
    Capability,
    Evidence,
    EvidenceData,
    InvestigationReport,
    ProviderTurn,
)
from datapulse.modules.investigation.findings import eligible_hypotheses, findings_for
from datapulse.modules.telemetry.public import evaluate


class EvidenceSource(Protocol):
    def get(self, capability: Capability) -> Evidence: ...


class Provider(Protocol):
    def turn(self, context: dict[str, Any], timeout: float) -> ProviderTurn: ...


def question_intent(question: str, rule: str) -> list[Capability]:
    if not question.strip() or len(question) > 1000:
        raise ValueError("Question must contain 1–1000 characters")
    result: list[Capability] = ["pipeline"]
    primary: Capability = (
        "kafka" if rule == "consumer_lag" else "etl" if rule == "etl_failure" else "pipeline"
    )
    if primary not in result:
        result.append(primary)
    lowered = question.lower()
    for capability, words in (
        ("kafka", ("kafka", "lag", "consumer", "redpanda")),
        ("etl", ("etl", "job", "transform", "dataset")),
        ("kubernetes", ("kubernetes", "k8s", "pod", "workload")),
    ):
        if any(word in lowered for word in words) and capability not in result:
            result.append(capability)  # type: ignore[arg-type]
    return result


class DataOpsOrchestrator:
    def __init__(
        self,
        config: InvestigationConfig,
        policy: ReliabilityPolicy,
        source: EvidenceSource,
        provider: Provider | None = None,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self.config, self.policy, self.source = config, policy, source
        self.provider, self.clock = provider, clock

    def run(
        self,
        investigation_id: UUID,
        incident_id: UUID,
        question: str,
        incident: Evidence,
    ) -> InvestigationReport:
        rule = incident.data.result.rule if incident.data.result else "pipeline_freshness"
        intent = question_intent(question, rule)
        deadline = self.clock() + self.config.deadline_seconds
        evidence = [incident]
        trace: list[Capability] = []
        cache: dict[str, Evidence] = {}
        limitations: list[str] = []
        inputs = outputs = 0
        mode: Literal["offline", "fallback", "model_assisted"] = (
            "offline" if self.provider is None else "fallback"
        )
        prioritized: list[str] = []
        selected_hypotheses: list[str] | None = None

        def collect(name: Capability) -> None:
            if len(trace) >= self.config.max_tool_calls or self.clock() >= deadline:
                raise TimeoutError("investigation_budget_exhausted")
            trace.append(name)
            if name in cache:
                return
            try:
                item = self.source.get(name)
                if item.source != name or len(item.model_dump_json().encode()) > 16384:
                    raise ValueError("Invalid tool evidence")
            except Exception:
                item = Evidence.create(
                    source=name,
                    observed_at=None,
                    collected_at=datetime.now(UTC),
                    status="unavailable",
                    reason="not_available",
                    data=EvidenceData(),
                )
            cache[name] = item
            evidence.append(item)
            if item.status in {"unavailable", "stale"}:
                limitations.append(f"{name}:{item.reason}")
            elif name == "pipeline" and item.data.snapshot:
                for result in evaluate(item.data.snapshot, self.policy):
                    if result.rule != "consumer_lag" and result.status == "unknown":
                        limitations.append(f"pipeline:unknown:{result.rule}")

        try:
            for capability in intent:
                collect(capability)
            if self.provider:
                for _ in range(self.config.max_rounds):
                    remaining = deadline - self.clock()
                    if remaining <= 0:
                        raise TimeoutError("investigation_budget_exhausted")
                    findings = [f for item in evidence for f in findings_for(item, self.policy)]
                    hypotheses = eligible_hypotheses(evidence, self.policy)
                    context = dict(
                        intent=intent,
                        evidence=[e.model_dump(mode="json") for e in evidence],
                        findings=[f.model_dump(mode="json") for f in findings],
                        allowed_hypotheses=[h.code for h in hypotheses],
                        allowed_tools=list(TOOL_NAMES),
                    )
                    response = self.provider.turn(
                        context, min(remaining, self.config.provider_timeout_seconds)
                    )
                    inputs += response.input_tokens
                    outputs += response.output_tokens
                    if response.calls:
                        for call in response.calls:
                            if call.arguments:
                                raise ValueError("Tool arguments are forbidden")
                            collect(call.name)
                        continue
                    assert response.selection is not None
                    selection = response.selection
                    valid_ids, valid_codes = {f.id for f in findings}, {h.code for h in hypotheses}
                    if (
                        not set(selection.prioritized_finding_ids) <= valid_ids
                        or not set(selection.hypothesis_codes) <= valid_codes
                    ):
                        raise ValueError("Unsupported model claim")
                    prioritized = list(dict.fromkeys(selection.prioritized_finding_ids))
                    selected_hypotheses = list(selection.hypothesis_codes)
                    mode = "model_assisted"
                    break
                else:
                    limitations.append("model_round_budget_exhausted")
        except TimeoutError:
            limitations.append("investigation_or_provider_timeout")
        except Exception:
            # Provider payloads, exception text and raw question text never enter reports.
            limitations.append("provider_output_or_dependency_rejected")
        if self.clock() > deadline:
            limitations.append("investigation_deadline_exceeded")
        if self.provider and mode != "model_assisted":
            limitations.append("deterministic_fallback")
        findings = [f for item in evidence for f in findings_for(item, self.policy)]
        hypotheses = eligible_hypotheses(evidence, self.policy)
        if selected_hypotheses is not None:
            hypotheses = [h for h in hypotheses if h.code in selected_hypotheses]
        return InvestigationReport(
            investigation_id=investigation_id,
            incident_id=incident_id,
            intent=intent,
            state="partial" if limitations else "completed",
            mode=mode,
            model=self.config.model if self.provider else None,
            evidence=evidence,
            findings=findings,
            prioritized_finding_ids=prioritized,
            hypotheses=hypotheses,
            limitations=list(dict.fromkeys(limitations)),
            tool_trace=trace,
            input_tokens=inputs,
            output_tokens=outputs,
            usage_complete=self.provider is None or mode == "model_assisted",
        )
