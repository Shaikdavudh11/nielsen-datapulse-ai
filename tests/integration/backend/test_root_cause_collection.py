from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from datapulse.core.config import Settings
from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.core.root_cause_config import RootCausePolicy
from datapulse.modules.incidents.public import IncidentService
from datapulse.modules.telemetry.public import ReliabilitySnapshot
from datapulse.workflows.root_cause_evidence import collect, saved_signals


def test_related_history_scope_original_measurements_and_unavailable_readers(database):
    db, _, url = database
    now, group, job = datetime.now(UTC), "rca-" + uuid4().hex, uuid4()
    settings = Settings(
        database_url=url,
        root_cause=RootCausePolicy(kubernetes_enabled=True, observability_enabled=True),
    )
    ids = []
    with db.transaction() as session:
        service = IncidentService(session)
        for scope, job_id in ((group, job), (group, uuid4()), ("foreign-" + group, job)):
            report = service.evaluate(
                ReliabilitySnapshot(
                    observed_at=now,
                    group=scope,
                    job_id=job_id,
                    heartbeat_at=now,
                    consumer_running=True,
                    lag=2000,
                    failed=True,
                    missing=3,
                ),
                ReliabilityPolicy(),
            )
            ids.append(
                next(d.incident_id for d in report.decisions if d.result.rule == "etl_failure")
            )
        incident = service.get(ids[0])
        history = service.related(ids[0], now - timedelta(seconds=300), now)
    assert not history.truncated and len(history.records) == 3
    projected = saved_signals(history, now)
    assert {s.code for s in projected} == {"lag_high", "etl_failed", "input_missing"}
    assert all(s.group == group for s in projected)
    assert all(s.job_id in {None, job} for s in projected)
    lag = next(s for s in projected if s.code == "lag_high")
    assert lag.observed_at == now and lag.value == 2000 and lag.threshold == 1000
    with (
        patch(
            "datapulse.workflows.root_cause_evidence.read_metrics",
            side_effect=TimeoutError("secret"),
        ),
        patch(
            "datapulse.workflows.root_cause_evidence.read_logs", side_effect=TimeoutError("secret")
        ),
        patch(
            "datapulse.workflows.root_cause_evidence.read_history",
            side_effect=TimeoutError("secret"),
        ),
    ):
        bundle = collect(db, settings, incident)
    assert {s.code for s in bundle.signals} == {"lag_high", "etl_failed", "input_missing"}
    assert {c.kind for c in bundle.coverage if c.reason == "not_available"} == {
        "metric",
        "log",
        "kubernetes_event",
        "deployment",
        "etl_history",
    }
    assert "secret" not in bundle.model_dump_json()


def test_saved_history_and_signal_budgets_are_disclosed(database):
    db, _, url = database
    group, start = "bounded-" + uuid4().hex, datetime.now(UTC) - timedelta(seconds=60)
    with db.transaction() as session:
        service = IncidentService(session)
        for index in range(45):
            at = start + timedelta(seconds=index)
            report = service.evaluate(
                ReliabilitySnapshot(
                    observed_at=at,
                    group=group,
                    heartbeat_at=at,
                    consumer_running=True,
                    lag=2000 + index,
                ),
                ReliabilityPolicy(),
            )
        incident = service.get(
            next(d.incident_id for d in report.decisions if d.result.rule == "consumer_lag")
        )
        history = service.related(incident.id, start, datetime.now(UTC))
    assert len(history.records) == 40 and history.truncated
    with (
        patch("datapulse.workflows.root_cause_evidence.read_metrics") as metric,
        patch("datapulse.workflows.root_cause_evidence.read_logs") as log,
        patch("datapulse.workflows.root_cause_evidence.read_history") as kube,
    ):
        bundle = collect(db, Settings(database_url=url), incident)
    metric.assert_not_called()
    log.assert_not_called()
    kube.assert_not_called()
    assert len(bundle.signals) == 8
    assert next(c for c in bundle.coverage if c.kind == "kafka_status").reason == "truncated"
