"""Facts are rendered from typed evidence; a model cannot supply factual prose."""

from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.modules.investigation.contracts import Evidence, Finding, Hypothesis
from datapulse.modules.telemetry.public import evaluate


def findings_for(evidence: Evidence, policy: ReliabilityPolicy) -> list[Finding]:
    if evidence.status not in {"available", "historical"}:
        return []
    findings: list[Finding] = []

    def add(field: str, text: str) -> None:
        findings.append(
            Finding(
                id=f"{evidence.id}:{field}",
                capability=evidence.source,
                text=text,
                evidence_id=evidence.id,
                field=field,
                historical=evidence.status == "historical",
            )
        )

    data = evidence.data
    if evidence.source == "incident" and data.result:
        r = data.result
        add(
            "result",
            f"Recorded {r.rule} condition: {r.status}; value {r.value}; threshold {r.threshold}.",
        )
    if evidence.source in {"pipeline", "kafka"} and data.snapshot:
        for r in evaluate(data.snapshot, policy):
            if (evidence.source == "kafka") != (r.rule == "consumer_lag"):
                continue
            if r.status in {"unknown", "disabled"}:
                continue
            add(
                f"snapshot.{r.rule}",
                f"{r.rule}: {r.status}; measured value {r.value}; threshold {r.threshold}.",
            )
    if evidence.source == "etl" and data.job:
        job = data.job
        add("job.state", f"Stored ETL job state: {job.state}; attempt {job.attempt}.")
        for index, attempt in enumerate(job.history):
            if attempt.code:
                add(
                    f"job.history.{index}.code",
                    f"ETL attempt {attempt.attempt} recorded failure code {attempt.code} "
                    f"at {attempt.at.isoformat()}.",
                )
    if evidence.source == "kubernetes":
        for index, workload in enumerate(data.workloads):
            add(
                f"workloads.{index}",
                f"Workload {workload.workload}: {workload.ready}/{workload.pods} "
                f"observed pods ready; {workload.restarts} recorded container restarts.",
            )
            if workload.reasons:
                add(
                    f"workloads.{index}.reasons",
                    f"Workload {workload.workload} reports reasons: {', '.join(workload.reasons)}.",
                )
    return findings


def eligible_hypotheses(evidence: list[Evidence], policy: ReliabilityPolicy) -> list[Hypothesis]:
    hypotheses: dict[str, Hypothesis] = {}
    for item in evidence:
        if item.status != "available":
            continue
        snapshot, job = item.data.snapshot, item.data.job
        if item.source == "kafka" and snapshot:
            lag = next(r for r in evaluate(snapshot, policy) if r.rule == "consumer_lag")
            if lag.status == "breached":
                hypotheses["processing_backlog"] = Hypothesis(
                    code="processing_backlog",
                    evidence_ids=[item.id],
                    text="Processing may be falling behind arrivals; compare arrival and "
                    "consumption rates before assigning a cause.",
                )
        if (job and any(h.code == "incomplete_input" for h in job.history)) or (
            snapshot and snapshot.missing is not None and snapshot.missing > policy.max_missing
        ):
            hypotheses["input_arrival_gap"] = Hypothesis(
                code="input_arrival_gap",
                evidence_ids=[item.id],
                text="Expected input may not have arrived or completed storage; trace the "
                "manifest identities before assigning a cause.",
            )
        if any(w.ready < w.pods or w.restarts > 0 for w in item.data.workloads):
            hypotheses["workload_instability"] = Hypothesis(
                code="workload_instability",
                evidence_ids=[item.id],
                text="Workload instability may contribute to processing delays; temporal "
                "correlation with this incident is not established.",
            )
    return list(hypotheses.values())
