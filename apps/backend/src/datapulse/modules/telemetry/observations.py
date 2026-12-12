"""Read-only aggregates owned by telemetry, including short-lived ETL processes."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select

from datapulse.core.database import Database
from datapulse.core.observability import DURATION_BUCKETS
from datapulse.modules.telemetry.job_models import ProcessingJob
from datapulse.modules.telemetry.models import Receipt
from datapulse.modules.telemetry.repository import TelemetryRepository


def snapshot(database: Database | None, group: str) -> dict[str, Any]:
    if database is None:
        raise RuntimeError("Database is not configured")
    now = datetime.now(UTC)
    with database.transaction() as session:
        states = dict.fromkeys(("pending", "running", "completed", "failed", "retrying"), 0)
        states.update(
            session.execute(select(ProcessingJob.state, func.count()).group_by(ProcessingJob.state))
            .tuples()
            .all()
        )
        elapsed = func.extract("epoch", ProcessingJob.finished_at - ProcessingJob.started_at)
        row = session.execute(
            select(
                func.coalesce(func.sum(elapsed), 0),
                func.count(),
                *[func.count().filter(elapsed <= bound) for bound in DURATION_BUCKETS],
            ).where(ProcessingJob.state == "completed")
        ).one()
        values = dict(
            states=states,
            jobs_failed=states["failed"],
            events_stored=session.scalar(
                select(func.count()).select_from(Receipt).where(Receipt.state == "stored")
            ),
            duration_sum=float(row[0]),
            duration_buckets=[(str(bound), row[i + 2]) for i, bound in enumerate(DURATION_BUCKETS)]
            + [("+Inf", row[1])],
            collected_at_seconds=now.timestamp(),
        )
    consumer = TelemetryRepository(database).health(group)
    values.update(
        consumer_healthy=int(consumer.status == "ok"),
        consumer_heartbeat_seconds=consumer.heartbeat_at.timestamp()
        if consumer.heartbeat_at
        else 0,
        consumer_processed=consumer.processed or 0,
        consumer_rejected=consumer.rejected or 0,
    )
    if consumer.status == "ok" and consumer.lag is not None:
        values["consumer_lag"] = consumer.lag
    return values
