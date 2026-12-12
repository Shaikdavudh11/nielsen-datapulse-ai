from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from datapulse.core.config import Settings
from datapulse.core.reliability_config import RULES, ReliabilityPolicy
from datapulse.modules.telemetry.reliability import ReliabilitySnapshot, evaluate

NOW = datetime(2026, 12, 12, tzinfo=UTC)


def healthy(**changes):
    data = dict(
        observed_at=NOW,
        group="demo",
        coverage_start=NOW - timedelta(seconds=600),
        heartbeat_at=NOW,
        consumer_running=True,
        lag=1000,
        last_processed_at=NOW,
        failed=False,
        schema_drift=0,
        duplicates=0,
        missing=0,
        stored_in_window=3,
        completeness=1,
    )
    data.update(changes)
    return ReliabilitySnapshot(**data)


def results(snapshot, policy=None):
    return {r.rule: r for r in evaluate(snapshot, policy or ReliabilityPolicy())}


@pytest.mark.parametrize(
    "rule,changes",
    [
        ("consumer_lag", dict(lag=1001)),
        ("pipeline_freshness", dict(last_processed_at=NOW - timedelta(seconds=301))),
        ("etl_failure", dict(failed=True)),
        ("schema_drift", dict(schema_drift=1)),
        ("duplicate_records", dict(duplicates=1)),
        ("missing_records", dict(missing=1)),
        ("processing_throughput", dict(stored_in_window=2)),
        ("dataset_completeness", dict(completeness=0.99)),
    ],
)
def test_each_failure_is_classified_independently(rule, changes):
    observed = results(healthy(**changes))
    assert observed[rule].status == "breached"
    assert all(r.status == "healthy" for name, r in observed.items() if name != rule)
    assert observed[rule].severity == (
        "critical"
        if rule in {"etl_failure", "schema_drift", "missing_records", "dataset_completeness"}
        else "warning"
    )


def test_boundaries_and_deterministic_replay():
    snapshot = healthy(last_processed_at=NOW - timedelta(seconds=300))
    assert all(r.status == "healthy" for r in evaluate(snapshot, ReliabilityPolicy()))
    assert evaluate(snapshot, ReliabilityPolicy()) == evaluate(snapshot, ReliabilityPolicy())


@pytest.mark.parametrize(
    "changes",
    [
        dict(heartbeat_at=NOW - timedelta(seconds=30)),
        dict(heartbeat_at=NOW + timedelta(seconds=1)),
        dict(consumer_running=False),
        dict(lag=None),
    ],
)
def test_untrustworthy_lag_is_unknown(changes):
    assert results(healthy(**changes))["consumer_lag"].status == "unknown"


def test_missing_evidence_never_looks_healthy():
    snapshot = ReliabilitySnapshot(observed_at=NOW, group="demo")
    assert all(r.status == "unknown" for r in evaluate(snapshot, ReliabilityPolicy()))
    short = results(healthy(coverage_start=NOW - timedelta(seconds=299)))
    for name in ("schema_drift", "duplicate_records", "processing_throughput"):
        assert short[name].status == "unknown"
    assert (
        results(healthy(last_processed_at=NOW + timedelta(seconds=1)))["pipeline_freshness"].status
        == "unknown"
    )


def test_custom_thresholds_and_disabled_rules():
    policy = ReliabilityPolicy(
        max_lag=2,
        max_freshness_seconds=1,
        max_schema_drift=2,
        max_duplicates=2,
        max_missing=2,
        min_throughput=1,
        min_completeness=0.5,
    )
    observed = results(healthy(schema_drift=2, duplicates=2, missing=2, completeness=0.5), policy)
    assert observed["consumer_lag"].status == "breached"
    assert observed["processing_throughput"].status == "breached"
    assert all(
        observed[k].status == "healthy"
        for k in ("schema_drift", "duplicate_records", "missing_records", "dataset_completeness")
    )
    assert all(r.status == "disabled" for r in evaluate(healthy(), ReliabilityPolicy(enabled=())))
    assert len(RULES) == 8


@pytest.mark.parametrize(
    "field,value",
    [
        ("window_seconds", 0),
        ("max_lag", -1),
        ("max_lag", True),
        ("min_throughput", float("nan")),
        ("min_completeness", 1.1),
        ("enabled", ["invented"]),
        ("version", 2),
    ],
)
def test_invalid_policy_rejected(field, value):
    with pytest.raises(ValidationError):
        ReliabilityPolicy.model_validate({field: value})


def test_environment_policy_validation(monkeypatch):
    monkeypatch.setenv("DATAPULSE_RELIABILITY", '{"max_lag":42,"enabled":["consumer_lag"]}')
    assert Settings().reliability.max_lag == 42
    monkeypatch.setenv("DATAPULSE_RELIABILITY", '{"max_lag":-1}')
    with pytest.raises(ValidationError):
        Settings()
