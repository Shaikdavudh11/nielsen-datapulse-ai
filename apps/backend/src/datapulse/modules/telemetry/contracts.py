from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

TOPIC = "datapulse.audience.v1"
DLQ_TOPIC = "datapulse.audience.dlq.v1"
MAX_MESSAGE_BYTES = 65536


class AudienceEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    event_id: UUID
    source_id: str = Field(pattern=r"^synthetic-source-[0-9]{1,4}$")
    content_id: str = Field(pattern=r"^synthetic-content-[0-9]{1,6}$")
    event_type: Literal["play", "pause", "complete"]
    event_timestamp: AwareDatetime
    schema_version: Literal[1]
    synthetic: Literal[True]

    @field_validator("schema_version", mode="before")
    @classmethod
    def integer_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("Schema version must be an integer")
        return value

    @field_validator("synthetic", mode="before")
    @classmethod
    def boolean_marker(cls, value: object) -> object:
        if value is not True:
            raise ValueError("Only explicitly synthetic events are supported")
        return value


class ProcessedEvent(AudienceEvent):
    processing_timestamp: AwareDatetime


class DeadLetter(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    schema_version: Literal[1] = 1
    topic: str
    partition: int
    offset: int
    payload_sha256: str
    reason: Literal["invalid_message", "event_conflict"]


class ConsumerHealth(BaseModel):
    status: Literal["ok", "unavailable"]
    group_id: str
    checked_at: datetime
    heartbeat_at: datetime | None = None
    assigned_partitions: int = 0
    lag: int | None = None
    processed: int = 0
    rejected: int = 0


class EventConflict(Exception):
    pass
