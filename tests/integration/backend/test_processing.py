"""Real PostgreSQL transitions and deterministic storage fault injection."""

import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy import text

from datapulse.modules.simulation.public import generate_events
from datapulse.modules.telemetry.etl import DatasetRequest, EventRef
from datapulse.modules.telemetry.jobs import JobRepository, JobUnavailable
from datapulse.modules.telemetry.processing import DatasetService
from datapulse.modules.telemetry.repository import TelemetryRepository


class MemoryObjects:
    def __init__(self):
        self.data = {}
        self.uploads = []
        self.unavailable = False

    def get(self, key: str, max_bytes: int = 1024 * 1024) -> bytes:
        if key not in self.data:
            raise FileNotFoundError()
        return self.data[key]

    def put(self, key, data):
        if self.unavailable:
            raise TimeoutError("sensitive dependency message must never enter history")
        self.data[key] = data
        self.uploads.append((key, data))


@pytest.fixture
def pipeline(database):
    db, _, _ = database
    objects = MemoryObjects()
    receipts = TelemetryRepository(db)
    events = generate_events(12, uuid4().int, datetime(2026, 1, 1, tzinfo=UTC))
    for event in events:
        key, data = receipts.reserve(event)
        objects.data[key] = data
        receipts.mark_stored(event)
    request = DatasetRequest(
        job_id=uuid4(),
        events=[EventRef(source_id=e.source_id, event_id=e.event_id) for e in events],
    )
    jobs = JobRepository(db)
    jobs.submit(request)
    return db, jobs, objects, request, DatasetService(jobs, objects)


def make_due(db, job_id):
    with db.transaction() as session:
        session.execute(
            text("UPDATE telemetry_processing_jobs SET available_at=now() WHERE id=:id"),
            {"id": job_id},
        )


def test_publication_and_terminal_replay(pipeline):
    _, jobs, objects, request, service = pipeline
    result = service.run(request.job_id)
    assert result["state"] == "completed"
    assert result["started_at"] and result["finished_at"]
    assert [h["state"] for h in result["history"]] == ["pending", "running", "completed"]
    data = objects.data[result["output_key"]]
    assert sha256(data).hexdigest() == result["output_digest"]
    assert json.loads(data)["completeness"] == {"expected": 12, "actual": 12, "aggregated": 12}
    assert service.run(request.job_id) == result
    assert len(objects.uploads) == 1
    assert jobs.inspect(request.job_id)["output_key"] == result["output_key"]


@pytest.mark.parametrize("fault", ["missing", "malformed", "digest", "schema", "receipt"])
def test_invalid_input_never_publishes(pipeline, fault):
    db, jobs, objects, request, service = pipeline
    key = next(iter(objects.data))
    if fault == "missing":
        del objects.data[key]
    elif fault == "malformed":
        objects.data[key] = b"invalid JSON"
    elif fault in {"digest", "schema"}:
        data = json.loads(objects.data[key])
        data["content_id" if fault == "digest" else "schema_version"] = (
            "synthetic-content-999" if fault == "digest" else 2
        )
        objects.data[key] = json.dumps(data).encode()
    else:
        with db.transaction() as session:
            session.execute(
                text("UPDATE telemetry_receipts SET state='pending' WHERE event_id=:id"),
                {"id": request.events[0].event_id},
            )
    result = service.run(request.job_id)
    assert result["state"] == "failed" and result["attempt"] == 1
    assert result["output_key"] is None and not objects.uploads
    assert result["history"][-1]["code"] == (
        "digest_mismatch"
        if fault == "digest"
        else "incomplete_input"
        if fault == "receipt"
        else "invalid_artifact"
    )
    assert service.run(request.job_id) == jobs.inspect(request.job_id)


def test_upload_failure_retries_then_recovers(pipeline):
    db, _, objects, request, service = pipeline
    objects.unavailable = True
    result = service.run(request.job_id)
    assert result["state"] == "retrying" and result["output_key"] is None
    assert result["history"][-1]["code"] == "dependency_failure"
    assert "sensitive" not in json.dumps(result)
    objects.unavailable = False
    make_due(db, request.job_id)
    result = service.run(request.job_id)
    assert result["state"] == "completed" and result["attempt"] == 2
    assert [h["state"] for h in result["history"]] == [
        "pending",
        "running",
        "retrying",
        "running",
        "completed",
    ]


def test_dependency_outage_exhausts_retry_policy(pipeline):
    db, _, objects, request, service = pipeline
    objects.unavailable = True
    for attempt in range(1, 4):
        make_due(db, request.job_id)
        result = service.run(request.job_id)
        assert result["attempt"] == attempt
    assert result["state"] == "failed" and result["finished_at"]
    assert result["output_key"] is None and not objects.uploads


def test_crash_after_upload_replays_identical_artifact(pipeline):
    db, jobs, objects, request, service = pipeline
    with (
        patch.object(jobs, "finish", side_effect=ConnectionError("database unavailable")),
        pytest.raises(ConnectionError),
    ):
        service.run(request.job_id)
    result = jobs.inspect(request.job_id)
    assert result["state"] == "running" and result["output_key"] is None
    assert len(objects.uploads) == 1
    with db.transaction() as session:
        session.execute(
            text("UPDATE telemetry_processing_jobs SET lease_until=now() WHERE id=:id"),
            {"id": request.job_id},
        )
    result = service.run(request.job_id)
    assert result["state"] == "completed" and result["attempt"] == 2
    assert objects.uploads[0] == objects.uploads[1]
    assert result["history"][2]["code"] == "lease_expired"


def test_attempt_budget_stops_further_io(pipeline):
    _, jobs, objects, request, _ = pipeline
    times = iter([0, 61])
    result = DatasetService(jobs, objects, clock=lambda: next(times)).run(request.job_id)
    assert result["state"] == "retrying"
    assert not objects.uploads


def test_operator_cli_submit_run_show(pipeline, monkeypatch, capsys):
    from datapulse.etl_cli import main

    db, _, objects, request, _ = pipeline
    # The shared fixture supplies the disposable database URL to Settings.
    monkeypatch.setattr(
        "sys.stdin", io.TextIOWrapper(io.BytesIO(request.model_dump_json().encode()))
    )
    monkeypatch.setattr("sys.argv", ["etl", "submit"])
    main()
    assert json.loads(capsys.readouterr().out)["state"] == "pending"
    monkeypatch.setattr("datapulse.etl_cli.ObjectStore", lambda settings: objects)
    monkeypatch.setattr("sys.argv", ["etl", "run", str(request.job_id)])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["state"] == "completed"
    monkeypatch.setattr("sys.argv", ["etl", "show", str(request.job_id)])
    main()
    assert json.loads(capsys.readouterr().out) == result
    db.check()


def test_concurrent_claim_has_one_owner(pipeline):
    from threading import Barrier

    _, jobs, _, request, _ = pipeline
    ready = Barrier(2)

    def claim():
        ready.wait(timeout=5)
        try:
            return jobs.claim(request.job_id)
        except JobUnavailable:
            return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: claim(), range(2)))
    assert sum(result is not None for result in results) == 1
    result = jobs.inspect(request.job_id)
    assert result["attempt"] == 1
    assert [h["state"] for h in result["history"]] == ["pending", "running"]


def test_third_expired_claim_is_terminal(pipeline):
    db, jobs, _, request, _ = pipeline
    for _ in range(3):
        assert jobs.claim(request.job_id) is not None
        with db.transaction() as session:
            session.execute(
                text("UPDATE telemetry_processing_jobs SET lease_until=now() WHERE id=:id"),
                {"id": request.job_id},
            )
    assert jobs.claim(request.job_id) is None
    result = jobs.inspect(request.job_id)
    assert result["state"] == "failed" and result["attempt"] == 3
    assert result["finished_at"] and result["history"][-1]["code"] == "lease_expired"


def test_durable_metrics_include_short_lived_jobs(pipeline):
    from datapulse.modules.telemetry.observations import snapshot

    db, jobs, _, request, service = pipeline
    before = snapshot(db, "missing-group")
    assert before["consumer_healthy"] == 0 and "consumer_lag" not in before
    service.run(request.job_id)
    after = snapshot(db, "missing-group")
    assert after["states"]["completed"] == before["states"]["completed"] + 1
    assert after["duration_buckets"][-1][1] == before["duration_buckets"][-1][1] + 1
    assert after["duration_sum"] > before["duration_sum"]
    assert after["events_stored"] >= len(request.events)
    assert str(request.job_id) not in json.dumps(after)
