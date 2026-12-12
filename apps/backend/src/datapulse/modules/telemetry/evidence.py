"""Delivery evidence contains identity and digest only, never rejected payloads."""

import json
from hashlib import sha256

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from datapulse.core.database import Database
from datapulse.modules.telemetry.contracts import MAX_MESSAGE_BYTES, AudienceEvent
from datapulse.modules.telemetry.evidence_models import DeliveryEvidence


def schema_drift(payload: bytes) -> bool:
    if len(payload) > MAX_MESSAGE_BYTES:
        return False
    try:
        document = json.loads(payload)
    except (ValueError, UnicodeDecodeError):
        return False
    if not isinstance(document, dict):
        return False
    expected = {
        "event_id": str,
        "source_id": str,
        "content_id": str,
        "event_type": str,
        "event_timestamp": str,
        "schema_version": int,
        "synthetic": bool,
    }
    return (
        set(document) != set(expected)
        or any(type(document[key]) is not kind for key, kind in expected.items())
        or document["schema_version"] != 1
    )


class EvidenceRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def record(
        self,
        payload: bytes,
        topic: str,
        partition: int,
        offset: int,
        outcome: str,
        event: AudienceEvent | None,
    ) -> None:
        digest = sha256(payload).hexdigest()
        if outcome in {"invalid_message", "processed"} and schema_drift(payload):
            outcome = "schema_drift"
        with self.database.transaction() as session:
            session.execute(
                insert(DeliveryEvidence)
                .values(
                    topic=topic,
                    partition=partition,
                    offset=offset,
                    observed_at=func.clock_timestamp(),
                    outcome=outcome,
                    payload_sha256=digest,
                    source_id=event.source_id if event else None,
                    event_id=event.event_id if event else None,
                )
                .on_conflict_do_nothing(constraint="uq_delivery_coordinate")
            )
            saved = session.scalar(
                select(DeliveryEvidence.payload_sha256).where(
                    DeliveryEvidence.topic == topic,
                    DeliveryEvidence.partition == partition,
                    DeliveryEvidence.offset == offset,
                )
            )
            if saved != digest:
                raise ValueError("Broker coordinate reused with different content")
