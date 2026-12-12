from collections.abc import Callable
from hashlib import sha256
from time import sleep
from typing import Literal, Protocol

from pydantic import ValidationError

from datapulse.modules.telemetry.contracts import (
    DLQ_TOPIC,
    MAX_MESSAGE_BYTES,
    AudienceEvent,
    DeadLetter,
    EventConflict,
)


class ReceiptStore(Protocol):
    def reserve(self, event: AudienceEvent) -> tuple[str, bytes]: ...
    def mark_stored(self, event: AudienceEvent) -> None: ...


class ArtifactStore(Protocol):
    def put(self, key: str, data: bytes) -> None: ...


class Publisher(Protocol):
    def publish(self, topic: str, key: bytes, value: bytes) -> None: ...


class EvidenceStore(Protocol):
    def record(
        self,
        payload: bytes,
        topic: str,
        partition: int,
        offset: int,
        outcome: str,
        event: AudienceEvent | None,
    ) -> None: ...


class RecordProcessor:
    def __init__(
        self,
        receipts: ReceiptStore,
        objects: ArtifactStore,
        publisher: Publisher,
        wait: Callable[[float], None] = sleep,
        evidence: EvidenceStore | None = None,
    ) -> None:
        self.receipts, self.objects, self.publisher, self.wait = receipts, objects, publisher, wait
        self.evidence = evidence

    def process(self, payload: bytes, topic: str, partition: int, offset: int) -> str:
        for attempt in range(3):
            try:
                try:
                    if len(payload) > MAX_MESSAGE_BYTES:
                        raise ValueError("Message too large")
                    event = AudienceEvent.model_validate_json(payload)
                except (ValueError, ValidationError):
                    self.reject(payload, topic, partition, offset, "invalid_message")
                    if self.evidence:
                        self.evidence.record(
                            payload, topic, partition, offset, "invalid_message", None
                        )
                    return "rejected"
                try:
                    key, data = self.receipts.reserve(event)
                except EventConflict:
                    self.reject(payload, topic, partition, offset, "event_conflict")
                    if self.evidence:
                        self.evidence.record(
                            payload, topic, partition, offset, "event_conflict", event
                        )
                    return "rejected"
                self.objects.put(key, data)
                self.receipts.mark_stored(event)
                if self.evidence:
                    self.evidence.record(payload, topic, partition, offset, "processed", event)
                return "processed"
            except Exception:
                if attempt == 2:
                    raise
                self.wait(0.25 * (2**attempt))
        raise AssertionError("Unreachable retry state")

    def reject(
        self,
        payload: bytes,
        topic: str,
        partition: int,
        offset: int,
        reason: Literal["invalid_message", "event_conflict"],
    ) -> None:
        letter = DeadLetter(
            topic=topic,
            partition=partition,
            offset=offset,
            payload_sha256=sha256(payload).hexdigest(),
            reason=reason,
        )
        self.publisher.publish(
            DLQ_TOPIC, f"{topic}:{partition}:{offset}".encode(), letter.model_dump_json().encode()
        )
