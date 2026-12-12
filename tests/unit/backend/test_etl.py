import json
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from datapulse.modules.simulation.public import generate_events
from datapulse.modules.telemetry.contracts import ProcessedEvent
from datapulse.modules.telemetry.etl import DatasetRequest, EventRef, InputInvalid, transform


def fixture():
    events = [
        ProcessedEvent(**e.model_dump(), processing_timestamp=datetime.now(UTC))
        for e in generate_events(10, 42, datetime(2026, 1, 1, tzinfo=UTC))
    ]
    request = DatasetRequest(
        job_id=uuid4(),
        events=[EventRef(source_id=e.source_id, event_id=e.event_id) for e in events],
    )
    return request, events


def test_deterministic_aggregation_and_enrichment():
    request, events = fixture()
    data = transform(request, events)
    assert data == transform(request, list(reversed(events)))
    assert data == transform(
        request.model_copy(update={"events": list(reversed(request.events))}), events
    )
    result = json.loads(data)
    assert result["completeness"] == {"expected": 10, "actual": 10, "aggregated": 10}
    assert sum(row["play"] + row["pause"] + row["complete"] for row in result["rows"]) == 10
    for row in result["rows"]:
        assert row["media_format"] == (
            "video" if int(row["content_id"].split("-")[-1]) % 2 == 0 else "audio"
        )


def test_utc_date_boundary():
    request, events = fixture()
    event = events[0].model_copy(
        update={"event_timestamp": datetime.fromisoformat("2026-01-01T00:30:00+02:00")}
    )
    one = DatasetRequest(job_id=uuid4(), events=[request.events[0]])
    assert json.loads(transform(one, [event]))["rows"][0]["event_date"] == "2025-12-31"


@pytest.mark.parametrize("mode", ["missing", "duplicate", "unexpected"])
def test_completeness_rejects_bad_membership(mode):
    request, events = fixture()
    if mode == "missing":
        events.pop()
    elif mode == "duplicate":
        events.append(events[0])
    else:
        events[0] = events[0].model_copy(update={"event_id": uuid4()})
    with pytest.raises(InputInvalid):
        transform(request, events)


def test_manifest_constraints():
    request, _ = fixture()
    for refs in [[], [request.events[0]] * 2, [request.events[0]] * 101]:
        with pytest.raises(ValidationError):
            DatasetRequest(job_id=uuid4(), events=refs)
