"""Pure versioned synthetic ETL rules, independent of storage and wall-clock time."""

import json
from collections import Counter
from datetime import UTC
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from datapulse.modules.telemetry.contracts import ProcessedEvent


class InputInvalid(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class EventRef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    source_id: str = Field(pattern=r"^synthetic-source-[0-9]{1,4}$")
    event_id: UUID

    def identity(self) -> tuple[str, UUID]:
        return self.source_id, self.event_id


class DatasetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    job_id: UUID
    events: list[EventRef] = Field(min_length=1, max_length=100)
    transform_version: Literal[1] = 1

    @model_validator(mode="after")
    def unique_manifest(self) -> "DatasetRequest":
        if len({event.identity() for event in self.events}) != len(self.events):
            raise ValueError("Duplicate manifest identity")
        return self

    def canonical_manifest(self) -> list[dict[str, str]]:
        return [
            event.model_dump(mode="json")
            for event in sorted(
                self.events, key=lambda event: (event.source_id, str(event.event_id))
            )
        ]


def transform(request: DatasetRequest, events: list[ProcessedEvent]) -> bytes:
    expected = {event.identity() for event in request.events}
    identities = [(event.source_id, event.event_id) for event in events]
    if len(set(identities)) != len(identities):
        raise InputInvalid("duplicate_input")
    if set(identities) != expected:
        raise InputInvalid("incomplete_input")
    groups: Counter[tuple[str, str, str, str]] = Counter()
    for event in events:
        day = event.event_timestamp.astimezone(UTC).date().isoformat()
        groups[event.source_id, event.content_id, day, event.event_type] += 1
    rows = []
    for source, content, day in sorted({key[:3] for key in groups}):
        counts = {
            kind: groups[source, content, day, kind] for kind in ("play", "pause", "complete")
        }
        rows.append(
            dict(
                source_id=source,
                content_id=content,
                event_date=day,
                media_format="video" if int(content.rsplit("-", 1)[1]) % 2 == 0 else "audio",
                **counts,
                total=sum(counts.values()),
            )
        )
    document = dict(
        dataset_version=1,
        transform_version=1,
        enrichment_version=1,
        job_id=str(request.job_id),
        synthetic=True,
        completeness=dict(
            expected=len(expected), actual=len(events), aggregated=sum(groups.values())
        ),
        manifest=request.canonical_manifest(),
        rows=rows,
    )
    return json.dumps(document, sort_keys=True, separators=(",", ":")).encode()


def dataset_key(job_id: UUID, data: bytes) -> tuple[str, str]:
    digest = sha256(data).hexdigest()
    return f"processed/datasets/{job_id}/{digest}.json", digest
