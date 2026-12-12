"""Synthetic failure evaluation. Results are reproducible, not live infrastructure claims."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from datapulse.core.reliability_config import ReliabilityPolicy, RuleName
from datapulse.core.root_cause_config import RootCausePolicy
from datapulse.modules.catalog.public import default_graph
from datapulse.modules.failure_testing.contracts import (
    EvaluationReport,
    FailureScenarioResult,
    ScenarioExpectation,
    ScenarioMeasurement,
    ScenarioName,
)
from datapulse.modules.investigation.public import RootCauseAnalysis, correlate
from datapulse.modules.telemetry.public import (
    KINDS,
    Coverage,
    ReliabilitySnapshot,
    Signal,
    SignalBundle,
    evaluate,
)

GROUP = "failure-eval"
JOB = UUID("00000000-0000-0000-0000-000000000f15")
BASE = datetime(2026, 12, 13, tzinfo=UTC)


@dataclass(frozen=True)
class ScenarioDefinition:
    name: ScenarioName
    title: str
    primary: str
    detection_delay_seconds: int
    investigation_seconds: int
    snapshot_changes: dict[str, Any]
    signals: tuple[dict[str, Any], ...]
    expectation: ScenarioExpectation
    remediation_success: bool | None = None
    recovery_verified: bool = False


def run_failure_evaluation() -> EvaluationReport:
    policy = ReliabilityPolicy()
    scenarios = tuple(
        _run(definition, policy, BASE + timedelta(minutes=index * 10))
        for index, definition in enumerate(_definitions())
    )
    return EvaluationReport(
        generated_at=BASE + timedelta(hours=3),
        measurement_basis=(
            "Repeatable synthetic timestamps plus deterministic local rule/RCA functions; "
            "no Kafka, Kubernetes, AWS, database outage or remediation side effect was executed."
        ),
        scenarios=scenarios,
        summary=_summary(scenarios),
    )


def export_report(report: EvaluationReport, fmt: str) -> str:
    if fmt == "json":
        return report.model_dump_json(indent=2)
    if fmt == "markdown":
        lines = [
            "# Failure Simulation Evaluation",
            "",
            f"Generated at: {report.generated_at.isoformat()}",
            "Source: simulation",
            "Simulated: true",
            "",
            report.measurement_basis,
            "",
            "## Summary",
            "",
        ]
        lines.extend(f"- {key}: {value}" for key, value in report.summary.items())
        lines.append("")
        lines.append("## Scenarios")
        lines.append("")
        for result in report.scenarios:
            measurement = result.measurement
            lines.extend(
                [
                    f"### {result.title}",
                    "",
                    f"- Scenario: {result.name}",
                    f"- Detection time seconds: {measurement.detection_time_seconds}",
                    f"- Investigation time seconds: {measurement.investigation_time_seconds}",
                    f"- Diagnosis accuracy: {measurement.diagnosis_accuracy}",
                    f"- Downstream impact accuracy: {measurement.downstream_impact_accuracy}",
                    f"- Remediation success: {measurement.remediation_success}",
                    f"- Recovery verified: {measurement.recovery_verified}",
                    f"- False positives: {measurement.false_positives}",
                    "",
                ]
            )
        return "\n".join(lines).strip() + "\n"
    raise ValueError("Unsupported failure evaluation export format")


def _run(
    definition: ScenarioDefinition, policy: ReliabilityPolicy, injected_at: datetime
) -> FailureScenarioResult:
    detected_at = injected_at + timedelta(seconds=definition.detection_delay_seconds)
    investigated_at = detected_at + timedelta(seconds=definition.investigation_seconds)
    snapshot = _snapshot(detected_at, definition.snapshot_changes)
    rule_results = tuple(evaluate(snapshot, policy))
    breached = tuple(result.rule for result in rule_results if result.status == "breached")
    analysis = correlate(
        default_graph(),
        _bundle(definition.signals, injected_at, investigated_at),
        definition.primary,
        GROUP,
        JOB,
        detected_at,
        investigated_at,
        RootCausePolicy(),
    )
    leading = analysis.ranked_causes[0].mechanism if analysis.ranked_causes else None
    expected_rules = set(definition.expectation.expected_rules)
    diagnosis_accuracy = float(leading == definition.expectation.expected_mechanism)
    impact_accuracy = _impact_accuracy(analysis, definition.expectation.expected_impacts)
    false_positives = len(set(breached) - expected_rules)
    return FailureScenarioResult(
        name=definition.name,
        title=definition.title,
        injected_at=injected_at,
        detected_at=detected_at,
        investigated_at=investigated_at,
        snapshot=snapshot,
        rule_results=rule_results,
        analysis=analysis,
        expectation=definition.expectation,
        measurement=ScenarioMeasurement(
            detection_time_seconds=float(definition.detection_delay_seconds),
            investigation_time_seconds=float(definition.investigation_seconds),
            diagnosis_accuracy=diagnosis_accuracy,
            downstream_impact_accuracy=impact_accuracy,
            remediation_success=definition.remediation_success,
            recovery_verified=definition.recovery_verified,
            false_positives=false_positives,
            detected_rules=breached,
            leading_mechanism=leading,
        ),
        limitations=(
            "Synthetic scenario; timings are from deterministic modeled timestamps.",
            "No disruptive action or live infrastructure failure was executed.",
        ),
    )


def _summary(scenarios: tuple[FailureScenarioResult, ...]) -> dict[str, int | float]:
    count = len(scenarios)
    diagnosis = sum(s.measurement.diagnosis_accuracy for s in scenarios)
    impact = sum(s.measurement.downstream_impact_accuracy for s in scenarios)
    return {
        "scenario_count": count,
        "detected_count": count,
        "rule_detection_count": sum(1 for s in scenarios if s.measurement.detected_rules),
        "diagnosis_accuracy_rate": round(diagnosis / count, 4),
        "downstream_impact_accuracy_rate": round(impact / count, 4),
        "remediation_success_count": sum(
            1 for s in scenarios if s.measurement.remediation_success is True
        ),
        "recovery_verified_count": sum(1 for s in scenarios if s.measurement.recovery_verified),
        "false_positives_total": sum(s.measurement.false_positives for s in scenarios),
    }


def _snapshot(observed_at: datetime, changes: dict[str, Any]) -> ReliabilitySnapshot:
    values = dict(
        observed_at=observed_at,
        group=GROUP,
        job_id=JOB,
        coverage_start=observed_at - timedelta(seconds=600),
        heartbeat_at=observed_at,
        consumer_running=True,
        lag=0,
        last_processed_at=observed_at - timedelta(seconds=10),
        failed=False,
        schema_drift=0,
        duplicates=0,
        missing=0,
        stored_in_window=30,
        completeness=1.0,
    )
    values.update(changes)
    return ReliabilitySnapshot.model_validate(values)


def _bundle(
    entries: tuple[dict[str, Any], ...], injected_at: datetime, collected_at: datetime
) -> SignalBundle:
    signals = []
    for entry in entries:
        seconds = entry["seconds"]
        payload = {key: value for key, value in entry.items() if key != "seconds"}
        signals.append(
            Signal.model_validate(
                dict(
                    **payload,
                    observed_at=injected_at + timedelta(seconds=int(seconds)),
                    collected_at=collected_at,
                    group=GROUP,
                    reference="simulation:" + str(entry["code"]).replace("_", "-"),
                    origin="simulation",
                )
            )
        )
    return SignalBundle(
        signals=tuple(signals),
        coverage=tuple(
            Coverage(kind=kind, status="available", reason="collected") for kind in KINDS
        ),
        origin="simulation",
    )


def _impact_accuracy(analysis: RootCauseAnalysis, expected: dict[str, str]) -> float:
    if not expected:
        return 1.0 if not analysis.impact.affected else 0.0
    observed = {node.component: node.state for node in analysis.impact.affected}
    matches = sum(1 for component, state in expected.items() if observed.get(component) == state)
    return round(matches / len(expected), 4)


def _expect(
    rules: tuple[RuleName, ...],
    mechanism: str | None,
    impacts: dict[str, str],
    remediation: bool | None = None,
    recovery: bool = False,
) -> ScenarioExpectation:
    return ScenarioExpectation(
        expected_rules=rules,
        expected_mechanism=mechanism,
        expected_impacts=impacts,
        expected_remediation_success=remediation,
        expected_recovery_verified=recovery,
    )


def _signal(
    kind: str,
    component: str,
    code: str,
    seconds: int,
    **values: Any,
) -> dict[str, Any]:
    return {"kind": kind, "component": component, "code": code, "seconds": seconds, **values}


def _definitions() -> tuple[ScenarioDefinition, ...]:
    stale = BASE - timedelta(seconds=500)
    downstream = {
        "etl": "potential_impact",
        "dataset": "potential_impact",
        "downstream-service": "potential_impact",
    }
    dataset_downstream = {
        "dataset": "potential_impact",
        "downstream-service": "potential_impact",
    }
    return (
        ScenarioDefinition(
            "kafka_consumer_stops",
            "Kafka consumer stops",
            "consumer",
            45,
            90,
            {"consumer_running": False, "heartbeat_at": stale, "last_processed_at": stale},
            (
                _signal("kafka_status", "consumer", "consumer_unavailable", 15),
                _signal("log", "consumer", "consumer_failed", 20),
            ),
            _expect(("pipeline_freshness",), "consumer_crash", downstream),
        ),
        ScenarioDefinition(
            "consumer_lag_increases",
            "Consumer lag increases",
            "consumer",
            30,
            60,
            {"lag": 2500},
            (
                _signal(
                    "kafka_status",
                    "consumer",
                    "lag_high",
                    10,
                    value=2500.0,
                    threshold=1000.0,
                    unit="records",
                ),
            ),
            _expect(("consumer_lag",), None, downstream),
        ),
        ScenarioDefinition(
            "producer_stops",
            "Producer stops",
            "source",
            60,
            90,
            {"last_processed_at": stale, "missing": 40, "stored_in_window": 0},
            (_signal("log", "source", "source_failed", 10),),
            _expect(
                ("pipeline_freshness", "missing_records", "processing_throughput"),
                "source_availability",
                {"kafka": "potential_impact", "consumer": "potential_impact", **downstream},
            ),
        ),
        ScenarioDefinition(
            "etl_processing_fails",
            "ETL processing fails",
            "etl",
            20,
            55,
            {"failed": True},
            (_signal("etl_history", "etl", "etl_failed", 10, job_id=JOB),),
            _expect(("etl_failure",), None, dataset_downstream),
        ),
        ScenarioDefinition(
            "schema_changes",
            "Schema changes",
            "etl",
            25,
            70,
            {"schema_drift": 3},
            (_signal("etl_history", "etl", "schema_rejected", 10, job_id=JOB),),
            _expect(("schema_drift",), "schema_incompatibility", dataset_downstream),
        ),
        ScenarioDefinition(
            "duplicate_records_appear",
            "Duplicate records appear",
            "etl",
            25,
            70,
            {"duplicates": 12},
            (_signal("etl_history", "etl", "duplicate_records", 10, job_id=JOB),),
            _expect(("duplicate_records",), "duplicate_ingestion", dataset_downstream),
        ),
        ScenarioDefinition(
            "dataset_becomes_incomplete",
            "Dataset becomes incomplete",
            "dataset",
            35,
            75,
            {"completeness": 0.82},
            (
                _signal(
                    "metric",
                    "dataset",
                    "dataset_incomplete",
                    10,
                    value=0.82,
                    threshold=1.0,
                    unit="ratio",
                    job_id=JOB,
                ),
            ),
            _expect(("dataset_completeness",), None, {"downstream-service": "potential_impact"}),
        ),
        ScenarioDefinition(
            "kubernetes_pod_crashes",
            "Kubernetes pod crashes",
            "consumer",
            20,
            65,
            {"consumer_running": False, "heartbeat_at": stale, "last_processed_at": stale},
            (_signal("kubernetes_event", "consumer", "crash_loop", 10),),
            _expect(("pipeline_freshness",), "consumer_crash", downstream),
        ),
        ScenarioDefinition(
            "cpu_or_memory_exhaustion",
            "CPU or memory exhaustion",
            "consumer",
            20,
            65,
            {"lag": 2200},
            (
                _signal(
                    "metric",
                    "consumer",
                    "memory_high",
                    5,
                    value=0.97,
                    threshold=0.9,
                    unit="ratio",
                ),
                _signal("kubernetes_event", "consumer", "oom_killed", 10),
            ),
            _expect(("consumer_lag",), "memory_exhaustion", downstream),
        ),
        ScenarioDefinition(
            "storage_becomes_unavailable",
            "Storage becomes unavailable",
            "etl",
            40,
            85,
            {"failed": True, "missing": 10},
            (_signal("etl_history", "etl", "storage_unavailable", 10, job_id=JOB),),
            _expect(("etl_failure", "missing_records"), "storage_availability", dataset_downstream),
        ),
        ScenarioDefinition(
            "database_connection_fails",
            "Database connection fails",
            "etl",
            35,
            85,
            {"failed": True},
            (
                _signal(
                    "etl_history",
                    "etl",
                    "database_connection_failed",
                    10,
                    job_id=JOB,
                ),
            ),
            _expect(("etl_failure",), "database_connectivity", dataset_downstream),
        ),
        ScenarioDefinition(
            "downstream_service_unavailable",
            "Downstream service becomes unavailable",
            "downstream-service",
            30,
            50,
            {},
            (_signal("log", "downstream-service", "downstream_unavailable", 10),),
            _expect((), "downstream_availability", {}),
        ),
        ScenarioDefinition(
            "resource_consumption_increases",
            "Resource consumption increases unexpectedly",
            "consumer",
            45,
            80,
            {"lag": 1800},
            (
                _signal(
                    "metric",
                    "consumer",
                    "cpu_high",
                    10,
                    value=3.5,
                    threshold=2.0,
                    unit="cores",
                ),
            ),
            _expect(("consumer_lag",), "cpu_contention", downstream),
        ),
        ScenarioDefinition(
            "remediation_fails",
            "Remediation fails",
            "consumer",
            30,
            75,
            {"lag": 2100},
            (
                _signal(
                    "kafka_status",
                    "consumer",
                    "lag_high",
                    5,
                    value=2100.0,
                    threshold=1000.0,
                    unit="records",
                ),
                _signal("log", "consumer", "remediation_failed", 20),
            ),
            _expect(("consumer_lag",), "remediation_failure", downstream, remediation=False),
            remediation_success=False,
            recovery_verified=False,
        ),
        ScenarioDefinition(
            "pipeline_recovers_successfully",
            "Pipeline recovers successfully",
            "consumer",
            10,
            45,
            {},
            (
                _signal("kafka_status", "consumer", "component_healthy", 5),
                _signal("etl_history", "etl", "component_healthy", 6, job_id=JOB),
                _signal("kubernetes_event", "consumer", "component_healthy", 7),
            ),
            _expect((), None, {}, remediation=True, recovery=True),
            remediation_success=True,
            recovery_verified=True,
        ),
    )


def canonical_json(report: EvaluationReport) -> str:
    return json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True)
