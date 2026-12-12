"""Real PostgreSQL evidence and snapshot reads; object adapter is deterministic in memory."""

from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.modules.simulation.public import generate_events
from datapulse.modules.telemetry.contracts import TOPIC
from datapulse.modules.telemetry.etl import DatasetRequest, EventRef
from datapulse.modules.telemetry.evidence import EvidenceRepository
from datapulse.modules.telemetry.evidence_models import DeliveryEvidence
from datapulse.modules.telemetry.jobs import JobRepository
from datapulse.modules.telemetry.processing import DatasetService
from datapulse.modules.telemetry.reliability import evaluate
from datapulse.modules.telemetry.reliability_source import collect_snapshot
from datapulse.modules.telemetry.repository import TelemetryRepository
from datapulse.modules.telemetry.service import RecordProcessor


def make_event():
    return generate_events(1, uuid4().int, datetime.now(UTC))[0]


def test_coordinate_replay_conflict_and_redaction(database):
    db, _, _ = database
    evidence = EvidenceRepository(db)
    event = make_event()
    payload = event.model_dump_json().encode()
    evidence.record(payload, TOPIC, 0, 1, "processed", event)
    evidence.record(payload, TOPIC, 0, 1, "processed", event)
    with pytest.raises(ValueError):
        evidence.record(b"different", TOPIC, 0, 1, "invalid_message", None)
    evidence.record(
        b'{"schema_version":2,"secret":"private-canary"}', TOPIC, 0, 2, "invalid_message", None
    )
    with db.transaction() as session:
        rows = list(session.scalars(select(DeliveryEvidence)))
        assert len(rows) == 2
        assert rows[1].outcome == "schema_drift"
        assert rows[1].source_id is None
        assert "private-canary" not in str([r.__dict__ for r in rows])
    for statement in (
        "UPDATE telemetry_deliveries SET outcome='processed'",
        "DELETE FROM telemetry_deliveries",
        "TRUNCATE telemetry_deliveries",
    ):
        with pytest.raises(DBAPIError), db.transaction() as session:
            session.execute(text(statement))


def test_cross_window_duplicates_and_live_source_measurements(database):
    db, _, _ = database
    event = make_event()
    with db.transaction() as session:
        session.add(
            DeliveryEvidence(
                topic=TOPIC,
                partition=1,
                offset=1,
                observed_at=datetime.now(UTC) - timedelta(seconds=601),
                outcome="processed",
                payload_sha256="0" * 64,
                source_id=event.source_id,
                event_id=event.event_id,
            )
        )
    policy = ReliabilityPolicy()
    before = collect_snapshot(db, "reliability-test", policy)
    receipts, evidence = TelemetryRepository(db), EvidenceRepository(db)
    receipts.heartbeat("reliability-test", "running", 1, 1001, 0, 0)
    processor = RecordProcessor(receipts, Mock(), Mock(), evidence=evidence)
    payload = event.model_dump_json().encode()
    assert processor.process(payload, TOPIC, 1, 2) == "processed"
    assert processor.process(payload, TOPIC, 1, 2) == "processed"
    after = collect_snapshot(db, "reliability-test", policy)
    assert after.duplicates == before.duplicates + 1
    assert after.stored_in_window == before.stored_in_window + 1
    assert after.last_processed_at and after.lag == 1001
    results = {r.rule: r.status for r in evaluate(after, policy)}
    assert results["consumer_lag"] == results["duplicate_records"] == "breached"
    assert results["pipeline_freshness"] == "healthy"
    with db.transaction() as session:
        session.execute(
            text("UPDATE telemetry_consumers SET heartbeat_at=now()-interval '31 seconds'")
        )
    stale = collect_snapshot(db, "reliability-test", policy)
    assert evaluate(stale, policy)[0].status == "unknown"


def test_job_missing_and_published_dataset_evidence(database):
    db, _, _ = database
    event = make_event()
    request = DatasetRequest(
        job_id=uuid4(), events=[EventRef(source_id=event.source_id, event_id=event.event_id)]
    )
    jobs = JobRepository(db)
    jobs.submit(request)
    pending = collect_snapshot(db, "demo", ReliabilityPolicy(), request.job_id)
    assert pending.missing is None and pending.completeness is None
    claim = jobs.claim(request.job_id)
    jobs.finish(request.job_id, claim[1], code="incomplete_input", permanent=True)
    failed = collect_snapshot(db, "demo", ReliabilityPolicy(), request.job_id)
    assert failed.failed is True and failed.missing == 1
    with pytest.raises(KeyError):
        collect_snapshot(db, "demo", ReliabilityPolicy(), uuid4())

    receipts = TelemetryRepository(db)
    key, data = receipts.reserve(event)
    receipts.mark_stored(event)
    objects = Mock()
    stored = {key: data}
    objects.get.side_effect = lambda key, **kwargs: stored[key]
    objects.put.side_effect = lambda key, data: stored.update({key: data})
    request = request.model_copy(update={"job_id": uuid4()})
    jobs.submit(request)
    completed = DatasetService(jobs, objects).run(request.job_id)
    assert completed["state"] == "completed"
    good = collect_snapshot(db, "demo", ReliabilityPolicy(), request.job_id, objects)
    assert good.failed is False and good.missing == 0 and good.completeness == 1
    stored[completed["output_key"]] = b"corrupt"
    assert (
        collect_snapshot(db, "demo", ReliabilityPolicy(), request.job_id, objects).completeness == 0
    )
    objects.get.side_effect = TimeoutError()
    assert (
        collect_snapshot(db, "demo", ReliabilityPolicy(), request.job_id, objects).completeness
        is None
    )
    with db.transaction() as session:
        assert session.scalar(select(func.count()).select_from(DeliveryEvidence)) >= 1


def test_freshness_uses_first_storage_completion_not_reservation_or_replay(database):
    from datapulse.modules.telemetry.models import Receipt

    db, _, _ = database
    event = make_event()
    repo = TelemetryRepository(db)
    repo.reserve(event)
    with db.transaction() as session:
        row = session.get(Receipt, (event.source_id, event.event_id))
        assert row.stored_at is None
        row.processing_timestamp = datetime.now(UTC) - timedelta(days=1)
    repo.mark_stored(event)
    with db.transaction() as session:
        first = session.get(Receipt, (event.source_id, event.event_id)).stored_at
    repo.mark_stored(event)
    with db.transaction() as session:
        assert session.get(Receipt, (event.source_id, event.event_id)).stored_at == first
    snapshot = collect_snapshot(db, "demo", ReliabilityPolicy())
    assert snapshot.last_processed_at == first
    assert (snapshot.observed_at - first).total_seconds() < 5
