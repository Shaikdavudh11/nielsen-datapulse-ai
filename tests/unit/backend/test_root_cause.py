from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from pydantic import ValidationError

from datapulse.core.root_cause_config import RootCausePolicy
from datapulse.modules.catalog.public import DependencyGraph, default_graph
from datapulse.modules.investigation.root_cause import correlate
from datapulse.modules.telemetry.public import KINDS, Coverage, Signal, SignalBundle

ANCHOR = datetime(2026, 12, 13, tzinfo=UTC)
JOB = UUID(int=1)


def signal(kind, component, code, seconds, **values):
    return Signal(
        kind=kind,
        component=component,
        code=code,
        observed_at=ANCHOR + timedelta(seconds=seconds),
        collected_at=ANCHOR + timedelta(seconds=100),
        reference="fixture:event",
        group="demo",
        origin="simulation",
        **values,
    )


def bundle(signals):
    return SignalBundle(
        signals=tuple(signals),
        coverage=tuple(Coverage(kind=k, status="available", reason="collected") for k in KINDS),
        origin="simulation",
    )


def analyze(signals, graph=None, primary="etl"):
    return correlate(
        graph or default_graph(),
        bundle(signals),
        primary,
        "demo",
        JOB,
        ANCHOR,
        ANCHOR + timedelta(seconds=100),
        RootCausePolicy(),
    )


def failures():
    return [
        signal("deployment", "consumer", "deployment_changed", -80),
        signal("metric", "consumer", "memory_high", -40, value=0.97, threshold=0.9, unit="ratio"),
        signal("kubernetes_event", "consumer", "oom_killed", -30),
        signal("log", "consumer", "consumer_failed", -25),
        signal(
            "kafka_status", "consumer", "lag_high", -10, value=1500, threshold=1000, unit="records"
        ),
        signal("etl_history", "etl", "input_missing", 0, job_id=JOB),
        signal("metric", "dataset", "dataset_incomplete", 10, value=0.5, threshold=1, unit="ratio"),
    ]


def test_related_failures_rank_resource_exhaustion_and_show_potential_downstream_impact():
    result = analyze(failures())
    assert result.assessment == "probable"
    cause = result.ranked_causes[0]
    assert cause.component == "consumer" and cause.mechanism == "memory_exhaustion"
    assert cause.classification == "hypothesis" and cause.score == sum(cause.factors.values())
    assert set(cause.supporting_ids) <= {s.id for s in result.evidence.signals}
    assert result.related_failures == ["consumer", "dataset"]
    impacts = {n.component: n for n in result.impact.affected}
    assert impacts["etl"].state == "observed_failure"
    assert impacts["dataset"].state == "observed_failure"
    assert impacts["downstream-service"].state == "potential_impact"
    assert ["consumer", "etl", "dataset", "downstream-service"] in impacts[
        "downstream-service"
    ].paths
    assert all(f.classification == "observed_record" for f in result.confirmed_evidence)
    assert analyze(list(reversed(failures()))) == result


def test_temporally_late_mechanism_does_not_become_probable_cause():
    result = analyze(
        [
            signal("etl_history", "etl", "etl_failed", 0),
            signal("kubernetes_event", "consumer", "oom_killed", 20),
        ]
    )
    candidate = result.ranked_causes[0]
    assert candidate.factors["after_failure"] == -40 and not candidate.probable
    assert result.assessment == "undetermined"


def test_intervening_recovery_is_contradictory_and_preserves_risk_labels():
    healthy = signal("log", "consumer", "component_healthy", -5)
    result = analyze([*failures(), healthy])
    cause = next(c for c in result.ranked_causes if c.mechanism == "memory_exhaustion")
    assert healthy.id in cause.contradicting_ids and cause.factors["contradiction"] < 0
    later = signal("log", "dataset", "component_healthy", 20)
    recovery = analyze([*failures(), later])
    assert (
        next(n for n in recovery.impact.affected if n.component == "dataset").state
        == "observed_recovery"
    )


def test_deployment_alone_is_not_a_probable_cause():
    result = analyze(
        [
            signal("deployment", "etl", "deployment_changed", -20),
            signal("etl_history", "etl", "etl_failed", 0),
        ]
    )
    assert result.assessment == "undetermined"
    assert result.ranked_causes[0].mechanism == "deployment_association"
    assert result.ranked_causes[0].score <= 50


def test_scope_time_unknown_nodes_and_disconnected_failures_are_excluded():
    graph = DependencyGraph.model_validate(
        {
            **default_graph().canonical(),
            "nodes": [*default_graph().canonical()["nodes"], {"id": "isolated", "kind": "source"}],
        }
    )
    unrelated = [
        signal("log", "source", "source_failed", -400),
        signal("log", "source", "source_failed", 101),
        signal("log", "unknown", "source_failed", -10),
        signal("log", "isolated", "source_failed", -10),
        signal("etl_history", "etl", "input_missing", -10, job_id=UUID(int=2)),
    ]
    cross_group = Signal(**{**failures()[0].model_dump(exclude={"id", "group"}), "group": "other"})
    result = analyze([*failures(), *unrelated, cross_group], graph)
    assert set(result.excluded.values()) >= {
        "outside_window",
        "future_evidence",
        "unknown_component",
        "disconnected_component",
        "different_job",
        "different_group",
    }
    assert "isolated" not in result.related_failures
    assert result.ranked_causes[0].mechanism == "memory_exhaustion"


def test_duplicate_and_mirrored_sources_cannot_inflate_rank():
    original = failures()
    replay = Signal(
        **{**original[2].model_dump(exclude={"id", "reference"}), "reference": "fixture:replay"}
    )
    assert replay.id == original[2].id
    single = analyze(original)
    repeated = analyze([*original, replay, replay])
    assert repeated.ranked_causes == single.ranked_causes
    assert len(repeated.evidence.signals) == len(single.evidence.signals)
    assert repeated.excluded[replay.id] == "duplicate_observation"


def test_empty_evidence_incomplete_graph_and_missing_sources_are_honest():
    graph = default_graph().model_copy(update={"complete": False})
    result = correlate(
        graph,
        SignalBundle(signals=(), coverage=()),
        "etl",
        "demo",
        None,
        ANCHOR,
        ANCHOR,
        RootCausePolicy(),
    )
    assert result.assessment == "undetermined" and not result.ranked_causes
    assert not result.impact.affected and not result.impact.complete_graph
    assert "metric:coverage_missing" in result.limitations


def test_metric_claims_units_digest_and_provenance_are_validated():
    with pytest.raises(ValidationError):
        signal("metric", "consumer", "memory_high", -10, value=0.5, threshold=0.9, unit="ratio")
    with pytest.raises(ValidationError):
        signal("metric", "consumer", "memory_high", -10, value=0.95, threshold=0.9, unit="records")
    with pytest.raises(ValidationError):
        signal("log", "consumer", "oom_killed", -10)
    with pytest.raises(ValidationError):
        Signal(**{**failures()[0].model_dump(), "id": "forged"})
    with pytest.raises(ValidationError):
        SignalBundle(signals=(failures()[0],), coverage=(), origin="observed")
    assert Signal.model_validate_json(failures()[0].model_dump_json()) == failures()[0]
