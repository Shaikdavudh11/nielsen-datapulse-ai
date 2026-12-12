"""Destructive migration checks: only explicitly opted-in disposable databases."""

import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from alembic import command
from datapulse.core.config import Settings
from datapulse.core.database import Base, Database
from datapulse.main import create_app
from datapulse.modules.audit.public import AuditCreate, AuditService
from datapulse.modules.audit.repository import AuditRepository


@pytest.fixture(scope="module")
def database():
    url = os.environ.get("DATAPULSE_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set DATAPULSE_TEST_DATABASE_URL for disposable PostgreSQL tests")
    if (
        not (make_url(url).database or "").startswith("datapulse_test_")
        or os.environ.get("DATAPULSE_ALLOW_TEST_RESET") != "1"
    ):
        pytest.fail("Refusing reset: require datapulse_test_ name and DATAPULSE_ALLOW_TEST_RESET=1")
    config = Config(str(Path(__file__).resolve().parents[3] / "apps/backend/alembic.ini"))
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATAPULSE_DATABASE_URL", url)
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        db = Database(Settings(database_url=url))
        yield db, config, url
        db.close()


def event_command():
    return AuditCreate(
        actor_id=uuid4(),
        action="pipeline.created",
        resource_type="pipeline",
        resource_id=uuid4(),
        request_id=uuid4(),
    )


def test_migrations_metadata_and_probe(database):
    db, config, url = database
    command.check(config)
    with db.engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    with TestClient(create_app(Settings(database_url=url))) as client:
        assert client.get("/health/database").status_code == 200
    db.check()


def test_commit_and_rollback(database):
    db, _, _ = database
    with db.transaction() as session:
        event = AuditService(AuditRepository(session)).record(event_command())
    with db.transaction() as session:
        assert AuditService(AuditRepository(session)).get(event.id) == event
    with pytest.raises(RuntimeError), db.transaction() as session:
        cancelled = AuditService(AuditRepository(session)).record(event_command())
        raise RuntimeError("rollback both writes")
    with db.transaction() as session:
        assert AuditRepository(session).get(cancelled.id) is None


@pytest.mark.parametrize(
    "statement",
    ["UPDATE audit_logs SET action='changed'", "DELETE FROM audit_logs", "TRUNCATE audit_logs"],
)
def test_audit_mutation_is_blocked(database, statement):
    db, _, _ = database
    with pytest.raises(DBAPIError), db.transaction() as session:
        session.execute(text(statement))
    db.check()


def test_invalid_audit_row_rejected_by_database(database):
    db, _, _ = database
    with pytest.raises(DBAPIError), db.transaction() as session:
        session.execute(
            text("""INSERT INTO audit_logs
        (id, occurred_at, actor_id, action, resource_type, resource_id, request_id)
        VALUES (:id, now(), :actor, 'invalid action', 'pipeline', :resource, :request)"""),
            dict(id=uuid4(), actor=uuid4(), resource=uuid4(), request=uuid4()),
        )


def test_stale_pooled_connection_recovers(database):
    db, _, url = database
    with db.engine.connect() as connection:
        pid = connection.scalar(text("SELECT pg_backend_pid()"))
    other = Database(Settings(database_url=url))
    try:
        with other.engine.begin() as connection:
            assert connection.scalar(text("SELECT pg_terminate_backend(:pid)"), {"pid": pid})
        db.check()
    finally:
        other.close()


def test_downgrade_upgrade_cycle(database):
    db, config, _ = database
    db.close()
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    command.check(config)
    db.check()


def test_streaming_receipt_replay_and_conflict(database):
    from datetime import UTC, datetime

    from datapulse.modules.simulation.public import generate_events
    from datapulse.modules.telemetry.contracts import EventConflict
    from datapulse.modules.telemetry.repository import TelemetryRepository

    db, _, _ = database
    repo = TelemetryRepository(db)
    event = generate_events(1, 44, datetime.now(UTC))[0]
    first = repo.reserve(event)
    assert repo.reserve(event) == first
    repo.mark_stored(event)
    assert repo.reserve(event) == first
    with pytest.raises(EventConflict):
        repo.reserve(event.model_copy(update={"content_id": "synthetic-content-555"}))


def test_consumer_health_requires_fresh_assigned_heartbeat(database):
    from datapulse.modules.telemetry.repository import TelemetryRepository

    db, _, _ = database
    repo = TelemetryRepository(db)
    assert repo.health("test-group").status == "unavailable"
    repo.heartbeat("test-group", "running", 3, 0, 5, 1)
    assert repo.health("test-group").status == "ok"
    with db.transaction() as session:
        session.execute(
            text("UPDATE telemetry_consumers SET heartbeat_at=now()-interval '31 seconds'")
        )
    assert repo.health("test-group").status == "unavailable"
    repo.heartbeat("test-group", "running", 0, None, 5, 1)
    assert repo.health("test-group").status == "unavailable"
