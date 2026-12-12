"""Reproducible graph/time correlation. Heuristic ranks are not causal proof."""

from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict

from datapulse.core.root_cause_config import RootCausePolicy
from datapulse.modules.catalog.public import DependencyGraph
from datapulse.modules.incidents.public import ImpactReport, ObservedState, compute_impact
from datapulse.modules.telemetry.public import KINDS, SignalBundle

FAMILIES = {
    "metric": "telemetry",
    "kafka_status": "telemetry",
    "log": "application",
    "etl_history": "application",
    "kubernetes_event": "infrastructure",
    "deployment": "infrastructure",
}
MECHANISMS = {
    "oom_killed": ("memory_exhaustion", 45, True),
    "memory_high": ("memory_pressure", 25, False),
    "cpu_high": ("cpu_contention", 25, False),
    "image_pull_failed": ("image_pull_failure", 45, True),
    "crash_loop": ("consumer_crash", 35, True),
    "failed_scheduling": ("scheduling_failure", 40, True),
    "consumer_failed": ("consumer_crash", 25, False),
    "broker_probe_failed": ("broker_connectivity", 35, True),
    "source_failed": ("source_availability", 40, True),
    "input_missing": ("input_deficit", 25, True),
    "schema_rejected": ("schema_incompatibility", 35, True),
    "invalid_artifact": ("artifact_validation", 35, True),
    "digest_mismatch": ("artifact_integrity", 40, True),
    "duplicate_records": ("duplicate_ingestion", 35, True),
    "storage_unavailable": ("storage_availability", 40, True),
    "database_connection_failed": ("database_connectivity", 40, True),
    "downstream_unavailable": ("downstream_availability", 40, True),
    "consumer_unavailable": ("consumer_crash", 35, True),
    "remediation_failed": ("remediation_failure", 35, True),
    "deployment_changed": ("deployment_association", 10, False),
}


class AnalysisModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RankedCause(AnalysisModel):
    component: str
    mechanism: str
    classification: Literal["hypothesis"] = "hypothesis"
    score: int
    probable: bool
    supporting_ids: list[str]
    contradicting_ids: list[str]
    factors: dict[str, int]
    explanation: str


class EvidenceFact(AnalysisModel):
    evidence_id: str
    classification: Literal["observed_record"] = "observed_record"
    text: str


class RootCauseAnalysis(AnalysisModel):
    schema_version: Literal[1] = 1
    assessment: Literal["probable", "undetermined"]
    origin: Literal["observed", "simulation"]
    primary_component: str
    anchor: AwareDatetime
    as_of: AwareDatetime
    window_start: AwareDatetime
    window_end: AwareDatetime
    graph: DependencyGraph
    graph_digest: str
    policy: RootCausePolicy
    evidence: SignalBundle
    confirmed_evidence: list[EvidenceFact]
    related_failures: list[str]
    impact: ImpactReport
    ranked_causes: list[RankedCause]
    excluded: dict[str, str]
    limitations: list[str]


def correlate(
    graph: DependencyGraph,
    bundle: SignalBundle,
    primary: str,
    group: str,
    job_id: UUID | None,
    anchor: datetime,
    as_of: datetime,
    policy: RootCausePolicy,
) -> RootCauseAnalysis:
    if anchor.tzinfo is None or as_of.tzinfo is None or anchor > as_of:
        raise ValueError("Require an ordered aware analysis time window")
    graph.paths_from(primary)
    start, end = (
        anchor - timedelta(seconds=policy.before_seconds),
        min(as_of, anchor + timedelta(seconds=policy.after_seconds)),
    )
    nodes, accepted, excluded = {n.id for n in graph.nodes}, {}, {}
    connected = {primary}
    for _ in graph.nodes:
        for edge in graph.edges:
            if edge.source in connected or edge.target in connected:
                connected.update((edge.source, edge.target))
    for signal in sorted(bundle.signals, key=lambda s: (s.observed_at, s.id, s.reference)):
        reason = None
        if signal.observed_at > as_of or signal.collected_at > as_of:
            reason = "future_evidence"
        elif not start <= signal.observed_at <= end:
            reason = "outside_window"
        elif signal.component not in nodes:
            reason = "unknown_component"
        elif signal.component not in connected:
            reason = "disconnected_component"
        elif signal.group is not None and signal.group != group:
            reason = "different_group"
        elif signal.job_id is not None and signal.job_id != job_id:
            reason = "different_job"
        elif signal.id in accepted:
            reason = "duplicate_observation"
        if reason:
            excluded[signal.id] = reason
        else:
            accepted[signal.id] = signal
    signals = list(accepted.values())
    failures = [s for s in signals if s.code not in {"component_healthy", "deployment_changed"}]
    failing = {s.component for s in failures}
    states: dict[str, ObservedState] = {}
    by_node: dict[str, list[str]] = {}
    for node in nodes:
        observations = [
            s for s in signals if s.component == node and s.code != "deployment_changed"
        ]
        if not observations:
            continue
        last = max(observations, key=lambda s: (s.observed_at, s.id))
        had_failure = any(s.code != "component_healthy" for s in observations)
        states[node] = (
            ("observed_recovery" if had_failure else "observed_healthy")
            if last.code == "component_healthy"
            else "observed_failure"
        )
        by_node[node] = [s.id for s in observations]
    candidates: dict[tuple[str, str], RankedCause] = {}
    for signal in signals:
        if signal.code not in MECHANISMS:
            continue
        paths = graph.paths_from(signal.component)
        if primary not in paths:
            continue
        mechanism, base, direct = MECHANISMS[signal.code]
        same_node_failures = [s for s in failures if s.component == signal.component]
        if signal.code == "deployment_changed" and not any(
            s.observed_at >= signal.observed_at for s in same_node_failures
        ):
            continue
        support = [
            s
            for s in signals
            if s.component == signal.component
            and s.code != "component_healthy"
            and s.observed_at <= anchor
        ]
        later = [
            s
            for s in failures
            if s.component in paths
            and s.component != signal.component
            and s.observed_at >= signal.observed_at
        ]
        contradiction = [
            s
            for s in signals
            if s.component == signal.component
            and s.code == "component_healthy"
            and signal.observed_at <= s.observed_at <= anchor
        ]
        # Family grouping prevents mirrored application logs/history and metric/lag
        # samples from pretending to be multiple independent confirmations.
        families = {FAMILIES[s.kind] for s in support}
        factors = dict(
            mechanism=base,
            precedence=15 if signal.observed_at < anchor else 0,
            corroboration=min(10, max(0, len(families) - 1) * 5),
            downstream=min(15, len({s.component for s in later}) * 5),
            contradiction=-min(50, len({s.kind for s in contradiction}) * 25),
            after_failure=-40 if signal.observed_at > anchor else 0,
        )
        score = max(0, min(100, sum(factors.values())))
        if mechanism == "deployment_association":
            score = min(score, 50)
        probable = direct and score >= 60 and signal.observed_at <= anchor and primary in failing
        support_ids = sorted({signal.id, *(s.id for s in support), *(s.id for s in later)})
        candidate = RankedCause(
            component=signal.component,
            mechanism=mechanism,
            score=score,
            probable=probable,
            supporting_ids=support_ids,
            contradicting_ids=sorted(s.id for s in contradiction),
            factors=factors,
            explanation=f"{mechanism} on {signal.component} is a possible explanation along "
            f"{' -> '.join(paths[primary])}. Score {score} follows the recorded factors; "
            "temporal/dependency correlation is not proof of causation.",
        )
        key = (signal.component, mechanism)
        if key not in candidates or candidate.score > candidates[key].score:
            candidates[key] = candidate
    ranked = sorted(candidates.values(), key=lambda c: (-c.score, c.component, c.mechanism))[:10]
    limitations = ["Scores are heuristic support, not probabilities; causes remain hypotheses."]
    coverage = {c.kind: c for c in bundle.coverage}
    limitations.extend(
        f"{kind}:coverage_missing" if kind not in coverage else f"{kind}:{coverage[kind].reason}"
        for kind in KINDS
        if kind not in coverage or coverage[kind].status != "available"
    )
    if not graph.complete:
        limitations.append(
            "Dependency graph is explicitly incomplete; impact may extend beyond known paths."
        )
    if primary not in failing:
        limitations.append("No qualifying primary-component failure evidence in this window.")
    if any(reason == "unknown_component" for reason in excluded.values()):
        limitations.append("Some evidence references components absent from this graph version.")
    return RootCauseAnalysis(
        assessment="probable" if ranked and ranked[0].probable else "undetermined",
        origin=bundle.origin,
        primary_component=primary,
        anchor=anchor,
        as_of=as_of,
        window_start=start,
        window_end=end,
        graph=graph,
        graph_digest=graph.digest(),
        policy=policy,
        evidence=SignalBundle(
            signals=tuple(signals), coverage=bundle.coverage, origin=bundle.origin
        ),
        confirmed_evidence=[
            EvidenceFact(
                evidence_id=s.id,
                text=(
                    f"{s.kind} recorded {s.code} on {s.component} at {s.observed_at.isoformat()}"
                    + (
                        f"; value {s.value} {s.unit}, threshold {s.threshold}"
                        if s.value is not None
                        else ""
                    )
                    + "."
                ),
            )
            for s in signals
        ],
        related_failures=sorted(failing - {primary}),
        impact=compute_impact(graph, failing, states, by_node),
        ranked_causes=ranked,
        excluded=excluded,
        limitations=limitations,
    )
