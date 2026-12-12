"""Synthetic processing -> collected measurements -> classified PostgreSQL incidents.

Kafka delivery coordinates and object storage are simulated; the actual validation,
ingestion, ETL, snapshot collector and incident persistence run against PostgreSQL.
"""

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import uuid4

from sqlalchemy import select

from datapulse.core.reliability_config import RULES, ReliabilityPolicy
from datapulse.modules.incidents.models import Incident
from datapulse.modules.incidents.public import IncidentService
from datapulse.modules.simulation.public import generate_events
from datapulse.modules.telemetry.contracts import TOPIC
from datapulse.modules.telemetry.etl import DatasetRequest, EventRef
from datapulse.modules.telemetry.evidence import EvidenceRepository
from datapulse.modules.telemetry.evidence_models import DeliveryEvidence
from datapulse.modules.telemetry.jobs import JobRepository
from datapulse.modules.telemetry.models import Receipt
from datapulse.modules.telemetry.processing import DatasetService
from datapulse.modules.telemetry.public import collect_snapshot
from datapulse.modules.telemetry.repository import TelemetryRepository
from datapulse.modules.telemetry.service import RecordProcessor


def test_simulated_pipeline_generates_all_eight_incident_classes(database):
    db, _, _ = database
    now = datetime.now(UTC)
    group = "synthetic-reliability-demo"
    policy = ReliabilityPolicy()
    receipts, jobs = TelemetryRepository(db), JobRepository(db)
    objects, publisher = Mock(), Mock()
    artifacts = {}
    objects.put.side_effect = lambda key, data: artifacts.update({key: data})
    objects.get.side_effect = lambda key, **kwargs: artifacts[key]
    processor = RecordProcessor(receipts, objects, publisher, evidence=EvidenceRepository(db))
    event, missing = generate_events(2, uuid4().int, now)
    payload = event.model_dump_json().encode()
    assert processor.process(payload, TOPIC, 0, 1) == "processed"
    assert processor.process(payload, TOPIC, 0, 2) == "processed"
    drift = json.dumps({**event.model_dump(mode="json"), "schema_version": 2}).encode()
    assert processor.process(drift, TOPIC, 0, 3) == "rejected"
    publisher.publish.assert_called_once()

    # Age the fixture, not the system clock. Real evidence writes remain immutable.
    with db.transaction() as session:
        session.add(
            DeliveryEvidence(
                topic=TOPIC,
                partition=0,
                offset=0,
                observed_at=now - timedelta(seconds=601),
                outcome="invalid_message",
                payload_sha256="0" * 64,
            )
        )
        session.get(Receipt, (event.source_id, event.event_id)).stored_at = now - timedelta(
            seconds=601
        )
    receipts.heartbeat(group, "running", 1, 1001, 0, 0)
    request = DatasetRequest(
        job_id=uuid4(),
        events=[EventRef(source_id=e.source_id, event_id=e.event_id) for e in (event, missing)],
    )
    jobs.submit(request)
    assert DatasetService(jobs, objects).run(request.job_id)["state"] == "failed"

    def inspect(job_id):
        snapshot = collect_snapshot(db, group, policy, job_id, objects)
        with db.transaction() as session:
            return IncidentService(session).evaluate(snapshot, policy)

    failures = inspect(request.job_id)
    classifications = {d.result.rule for d in failures.decisions if d.transition == "opened"}
    assert classifications == set(RULES) - {"dataset_completeness"}
    assert all(
        d.result.severity
        == (
            "critical"
            if d.result.rule in {"etl_failure", "schema_drift", "missing_records"}
            else "warning"
        )
        for d in failures.decisions
        if d.transition == "opened"
    )

    complete_request = DatasetRequest(
        job_id=uuid4(), events=[EventRef(source_id=event.source_id, event_id=event.event_id)]
    )
    jobs.submit(complete_request)
    complete = DatasetService(jobs, objects).run(complete_request.job_id)
    assert complete["state"] == "completed"
    original = artifacts[complete["output_key"]]
    artifacts[complete["output_key"]] = b"synthetic-corruption"
    corrupt = inspect(complete_request.job_id)
    opened = next(d for d in corrupt.decisions if d.result.rule == "dataset_completeness")
    assert opened.transition == "opened" and opened.result.severity == "critical"
    classifications.add(opened.result.rule)
    assert classifications == set(RULES)
    with db.transaction() as session:
        saved = list(session.scalars(select(Incident).where(Incident.group == group)))
        assert {i.rule for i in saved} == set(RULES)
        assert all(i.status == "open" for i in saved)

    # Same evidence replay is ignored and creates no extra episodes.
    replay_snapshot = collect_snapshot(db, group, policy, complete_request.job_id, objects)
    with db.transaction() as session:
        service = IncidentService(session)
        service.evaluate(replay_snapshot, policy)
        replay = service.evaluate(replay_snapshot, policy)
        assert all(d.transition == "ignored" for d in replay.decisions)

    receipts.heartbeat(group, "running", 1, 0, 0, 0)
    artifacts[complete["output_key"]] = original
    recovery = inspect(complete_request.job_id)
    assert {d.result.rule for d in recovery.decisions if d.transition == "cleared"} == {
        "consumer_lag",
        "dataset_completeness",
    }
    with db.transaction() as session:
        assert all(
            row.status == "open"
            for row in session.scalars(select(Incident).where(Incident.group == group))
        )
    print("PASS persisted incident classifications: " + ", ".join(sorted(classifications)))
    print(
        "PASS repeat evaluation idempotency; "
        "healthy lag and dataset conditions cleared without resolving incidents"
    )
