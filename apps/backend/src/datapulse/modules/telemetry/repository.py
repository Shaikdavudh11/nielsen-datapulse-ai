from datetime import UTC, datetime
from hashlib import sha256

from sqlalchemy import func, update
from sqlalchemy.dialects.postgresql import insert

from datapulse.core.database import Database
from datapulse.modules.telemetry.contracts import (
    AudienceEvent,
    ConsumerHealth,
    EventConflict,
    ProcessedEvent,
)
from datapulse.modules.telemetry.models import ConsumerState, Receipt


class TelemetryRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def reserve(self, event: AudienceEvent) -> tuple[str, bytes]:
        digest = sha256(event.model_dump_json().encode()).hexdigest()
        key = f"processed/{event.source_id}/{event.event_id}/{digest}.json"
        with self.database.transaction() as session:
            session.execute(
                insert(Receipt)
                .values(
                    source_id=event.source_id,
                    event_id=event.event_id,
                    payload_sha256=digest,
                    processing_timestamp=datetime.now(UTC),
                    object_key=key,
                    state="pending",
                )
                .on_conflict_do_nothing()
            )
            row = session.get(Receipt, (event.source_id, event.event_id))
            assert row is not None
            if row.payload_sha256 != digest:
                raise EventConflict("Event identity was reused with different content")
            processed = ProcessedEvent(
                **event.model_dump(), processing_timestamp=row.processing_timestamp
            )
            return row.object_key, processed.model_dump_json().encode()

    def mark_stored(self, event: AudienceEvent) -> None:
        with self.database.transaction() as session:
            session.execute(
                update(Receipt)
                .where(
                    Receipt.source_id == event.source_id,
                    Receipt.event_id == event.event_id,
                    Receipt.state == "pending",
                )
                .values(state="stored", stored_at=func.clock_timestamp())
            )

    def heartbeat(
        self, group: str, status: str, assigned: int, lag: int | None, processed: int, rejected: int
    ) -> None:
        values = dict(
            group_id=group,
            heartbeat_at=datetime.now(UTC),
            status=status,
            assigned_partitions=assigned,
            lag=lag,
            processed=processed,
            rejected=rejected,
        )
        with self.database.transaction() as session:
            session.execute(
                insert(ConsumerState)
                .values(**values)
                .on_conflict_do_update(index_elements=[ConsumerState.group_id], set_=values)
            )

    def health(self, group: str) -> ConsumerHealth:
        now = datetime.now(UTC)
        with self.database.transaction() as session:
            row = session.get(ConsumerState, group)
            if row is None:
                return ConsumerHealth(status="unavailable", group_id=group, checked_at=now)
            healthy = (
                row.status == "running" and row.assigned_partitions > 0 and row.lag is not None
            )
            healthy = healthy and 0 <= (now - row.heartbeat_at).total_seconds() < 30
            return ConsumerHealth(
                status="ok" if healthy else "unavailable",
                group_id=group,
                checked_at=now,
                heartbeat_at=row.heartbeat_at,
                assigned_partitions=row.assigned_partitions,
                lag=row.lag,
                processed=row.processed,
                rejected=row.rejected,
            )
