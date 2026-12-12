"""Real PostgreSQL incident episodes, replay, concurrent writers and atomic evidence."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.modules.incidents.models import Incident, IncidentEvent
from datapulse.modules.incidents.public import IncidentService
from datapulse.modules.incidents.repository import IncidentRepository
from datapulse.modules.telemetry.public import ReliabilitySnapshot


@pytest.fixture
def observation():
    now = datetime.now(UTC)
    return ReliabilitySnapshot(
        observed_at=now,
        group=f"demo-{uuid4().hex}",
        job_id=uuid4(),
        coverage_start=now - timedelta(seconds=600),
        heartbeat_at=now,
        consumer_running=True,
        lag=0,
        last_processed_at=now,
        failed=False,
        schema_drift=0,
        duplicates=0,
        missing=0,
        stored_in_window=3,
        completeness=1,
    )


def record(db, snapshot, policy=None):
    with db.transaction() as session:
        return IncidentService(session).evaluate(snapshot, policy or ReliabilityPolicy())


def decision(report, rule):
    return next(d for d in report.decisions if d.result.rule == rule)


@pytest.mark.parametrize(
    "rule,changes",
    [
        ("consumer_lag", dict(lag=1001)),
        ("pipeline_freshness", dict(last_processed_at=datetime(2000, 1, 1, tzinfo=UTC))),
        ("etl_failure", dict(failed=True)),
        ("schema_drift", dict(schema_drift=1)),
        ("duplicate_records", dict(duplicates=1)),
        ("missing_records", dict(missing=1)),
        ("processing_throughput", dict(stored_in_window=0)),
        ("dataset_completeness", dict(completeness=0.5)),
    ],
)
def test_each_simulated_failure_persists_correct_classification(
    database, observation, rule, changes
):
    db, _, _ = database
    report = record(db, observation.model_copy(update=changes))
    opened = [d for d in report.decisions if d.transition == "opened"]
    assert len(opened) == 1 and opened[0].result.rule == rule
    with db.transaction() as session:
        incident = session.get(Incident, opened[0].incident_id)
        assert incident.rule == rule and incident.status == "open"
        assert incident.severity == opened[0].result.severity
        history = IncidentService(session).history(incident.id)
        assert len(history) == 1
        assert history[0]["result"]["rule"] == rule
        assert history[0]["policy"]["version"] == 1
        assert history[0]["evidence"]["group"] == observation.group


def test_repeat_unknown_disabled_clearing_recurrence_and_stale(database, observation):
    db, _, _ = database
    bad = observation.model_copy(update={"lag": 2000})
    first = decision(record(db, bad), "consumer_lag")
    assert first.transition == "opened"
    same = decision(record(db, bad), "consumer_lag")
    assert same.transition == "ignored"
    for seconds, changes, expected, policy in [
        (1, {}, "correlated", None),
        (2, {"lag": None}, "unchanged", None),
        (3, {}, "unchanged", ReliabilityPolicy(enabled=())),
        (4, {"lag": 0}, "cleared", None),
        (5, {}, "correlated", None),
    ]:
        current = bad.model_copy(
            update={"observed_at": bad.observed_at + timedelta(seconds=seconds), **changes}
        )
        d = decision(record(db, current, policy), "consumer_lag")
        assert d.transition == expected
        assert d.incident_id == first.incident_id
    stale = decision(record(db, observation), "consumer_lag")
    assert stale.transition == "ignored"
    with db.transaction() as session:
        history = IncidentService(session).history(first.incident_id)
        assert [e["transition"] for e in reversed(history)] == [
            "opened",
            "correlated",
            "unchanged",
            "unchanged",
            "cleared",
            "correlated",
        ]
        assert session.get(Incident, first.incident_id).resolved_at is None
        assert session.get(Incident, first.incident_id).status == "open"
        active = list(
            session.scalars(
                select(Incident).where(
                    Incident.group == observation.group, Incident.status == "open"
                )
            )
        )
        assert len(active) == 1


def test_concurrent_identical_evaluation_has_one_episode_and_event(database, observation):
    db, _, _ = database
    bad = observation.model_copy(update={"lag": 2000})
    ready = Barrier(2)

    def run(_):
        ready.wait(timeout=5)
        return decision(record(db, bad), "consumer_lag")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, range(2)))
    assert {d.transition for d in results} == {"opened", "ignored"}
    assert len({d.incident_id for d in results}) == 1
    with db.transaction() as session:
        assert len(IncidentService(session).history(results[0].incident_id)) == 1


def test_event_failure_rolls_back_episode(database, observation):
    db, _, _ = database
    original = IncidentRepository.add

    def fail_event(repo, row):
        if isinstance(row, IncidentEvent) and row.incident_id is not None:
            raise RuntimeError("simulated evidence write failure")
        original(repo, row)

    with patch.object(IncidentRepository, "add", fail_event), pytest.raises(RuntimeError):
        record(db, observation.model_copy(update={"lag": 2000}))
    with db.transaction() as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(Incident)
                .where(Incident.group == observation.group)
            )
            == 0
        )
        assert (
            session.scalar(
                select(func.count())
                .select_from(IncidentEvent)
                .where(IncidentEvent.evidence["group"].astext == observation.group)
            )
            == 0
        )


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE incident_events SET transition='changed'",
        "DELETE FROM incident_events",
        "TRUNCATE incident_events",
    ],
)
def test_evidence_is_append_only(database, statement):
    db, _, _ = database
    with pytest.raises(DBAPIError), db.transaction() as session:
        session.execute(text(statement))


def test_cli_collect_evaluate_list_history_and_redacted_error(database, monkeypatch, capsys):
    from datapulse.modules.telemetry.repository import TelemetryRepository
    from datapulse.reliability_cli import main

    db, _, _ = database
    group = f"cli-{uuid4().hex}"
    TelemetryRepository(db).heartbeat(group, "running", 1, 2000, 0, 0)
    monkeypatch.setenv("DATAPULSE_KAFKA_GROUP", group)
    monkeypatch.setattr("sys.argv", ["reliability", "evaluate"])
    main()
    result = json.loads(capsys.readouterr().out)
    opened = next(d for d in result["decisions"] if d["result"]["rule"] == "consumer_lag")
    assert opened["transition"] == "opened"
    monkeypatch.setattr("sys.argv", ["reliability", "list", "--status", "open"])
    main()
    assert any(
        i["id"] == opened["incident_id"] for i in json.loads(capsys.readouterr().out)["incidents"]
    )
    monkeypatch.setattr("sys.argv", ["reliability", "history", opened["incident_id"]])
    main()
    assert json.loads(capsys.readouterr().out)["events"][0]["result"]["rule"] == "consumer_lag"
    monkeypatch.setattr("sys.argv", ["reliability", "evaluate", "--job-id", str(uuid4())])
    with pytest.raises(SystemExit, match="check configuration"):
        main()
    assert not capsys.readouterr().out


def test_required_audit_is_atomic_and_has_system_actor(database, observation):
    from datapulse.modules.audit.models import AuditLog
    from datapulse.modules.incidents.service import DETECTOR_ACTOR

    db, _, _ = database
    bad = observation.model_copy(update={"lag": 2000})
    with (
        patch("datapulse.modules.incidents.service.record_event", side_effect=RuntimeError()),
        pytest.raises(RuntimeError),
    ):
        record(db, bad)
    with db.transaction() as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(Incident)
                .where(Incident.group == observation.group)
            )
            == 0
        )
        assert (
            session.scalar(
                select(func.count())
                .select_from(IncidentEvent)
                .where(IncidentEvent.evidence["group"].astext == observation.group)
            )
            == 0
        )
    opened = decision(record(db, bad), "consumer_lag")
    with db.transaction() as session:
        audit = session.scalar(select(AuditLog).where(AuditLog.resource_id == opened.incident_id))
        assert audit.actor_id == DETECTOR_ACTOR
        assert audit.action == "reliability.incident_opened"
        assert audit.request_id and audit.occurred_at
