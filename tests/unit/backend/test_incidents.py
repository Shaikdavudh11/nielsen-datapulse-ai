from datetime import UTC, datetime
from uuid import uuid4

import pytest

from datapulse.modules.incidents.service import fingerprint, transition
from datapulse.modules.telemetry.public import ReliabilitySnapshot, RuleResult


@pytest.mark.parametrize(
    "active,status,expected",
    [
        (False, "breached", "opened"),
        (True, "breached", "correlated"),
        (True, "healthy", "resolved"),
        (False, "healthy", "unchanged"),
        (True, "unknown", "unchanged"),
        (True, "disabled", "unchanged"),
        (False, "unknown", "unchanged"),
        (False, "disabled", "unchanged"),
    ],
)
def test_episode_transitions(active, status, expected):
    result = RuleResult(
        rule="consumer_lag",
        status=status,
        severity="warning",
        value=None,
        threshold=1000,
        reason="evidence_unavailable",
    )
    assert transition(active, result) == expected


def test_fingerprint_is_stable_and_separates_job_scopes():
    a = ReliabilitySnapshot(observed_at=datetime.now(UTC), group="demo", job_id=uuid4())
    b = a.model_copy(update={"job_id": uuid4()})
    assert fingerprint(a, "consumer_lag") == fingerprint(b, "consumer_lag")
    for rule in ("etl_failure", "missing_records", "dataset_completeness"):
        assert fingerprint(a, rule) != fingerprint(b, rule)
    assert fingerprint(a, "consumer_lag") != fingerprint(a, "pipeline_freshness")
    assert fingerprint(a, "consumer_lag") != fingerprint(
        a.model_copy(update={"group": "other"}), "consumer_lag"
    )
