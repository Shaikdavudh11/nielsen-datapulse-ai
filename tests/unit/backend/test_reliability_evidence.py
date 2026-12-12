import json
from datetime import UTC, datetime
from hashlib import sha256
from unittest.mock import Mock
from uuid import uuid4

import pytest

from datapulse.modules.simulation.public import generate_events
from datapulse.modules.telemetry.contracts import ProcessedEvent
from datapulse.modules.telemetry.etl import DatasetRequest, EventRef, transform
from datapulse.modules.telemetry.evidence import schema_drift
from datapulse.modules.telemetry.reliability_source import dataset_completeness
from datapulse.modules.telemetry.service import RecordProcessor
from datapulse.streaming import process_message


def event():
    return generate_events(1, 1234, datetime.now(UTC))[0]


@pytest.mark.parametrize(
    "change",
    [
        {"schema_version": 2},
        {"schema_version": True},
        {"content_id": 1},
        {"extra": "private-canary"},
        {"event_timestamp": 123},
    ],
)
def test_schema_structure_drift(change):
    document = event().model_dump(mode="json")
    document.update(change)
    assert schema_drift(json.dumps(document).encode())


def test_missing_field_is_drift_and_invalid_business_values_are_not():
    document = event().model_dump(mode="json")
    del document["source_id"]
    assert schema_drift(json.dumps(document).encode())
    document = event().model_dump(mode="json")
    document["event_type"] = "invalid-business-value"
    assert not schema_drift(json.dumps(document).encode())
    for raw in (b"{", b"[]", b"private-canary", b"x" * 65537):
        assert not schema_drift(raw)


def test_evidence_write_precedes_offset_and_failure_prevents_commit():
    receipts, objects, publisher, evidence, consumer = [Mock() for _ in range(5)]
    receipts.reserve.return_value = ("key", b"{}")
    message = Mock()
    message.value.return_value = event().model_dump_json().encode()
    message.topic.return_value, message.partition.return_value, message.offset.return_value = (
        "topic",
        0,
        1,
    )
    processor = RecordProcessor(receipts, objects, publisher, lambda _: None, evidence)
    order = Mock()
    order.attach_mock(evidence, "evidence")
    order.attach_mock(consumer, "consumer")
    process_message(consumer, processor, message)
    assert [call[0] for call in order.mock_calls] == ["evidence.record", "consumer.commit"]
    consumer.reset_mock()
    evidence.record.side_effect = RuntimeError("storage unavailable")
    with pytest.raises(RuntimeError):
        process_message(consumer, processor, message)
    consumer.commit.assert_not_called()


def dataset():
    original = event()
    request = DatasetRequest(
        job_id=uuid4(), events=[EventRef(source_id=original.source_id, event_id=original.event_id)]
    )
    data = transform(
        request, [ProcessedEvent(**original.model_dump(), processing_timestamp=datetime.now(UTC))]
    )
    return request, data


def test_valid_complete_and_partial_published_counts():
    request, data = dataset()
    assert dataset_completeness(data, sha256(data).hexdigest(), request) == 1
    doc = json.loads(data)
    doc["rows"] = []
    doc["completeness"].update(actual=0, aggregated=0)
    partial = json.dumps(doc).encode()
    assert dataset_completeness(partial, sha256(partial).hexdigest(), request) == 0


@pytest.mark.parametrize(
    "fault", ["digest", "manifest", "job", "counts", "rows", "version", "json"]
)
def test_inconsistent_dataset_is_incomplete(fault):
    request, data = dataset()
    doc = json.loads(data)
    if fault == "manifest":
        doc["manifest"] = []
    elif fault == "job":
        doc["job_id"] = str(uuid4())
    elif fault == "counts":
        doc["completeness"]["actual"] = True
    elif fault == "rows":
        doc["rows"][0]["total"] = 9
    elif fault == "version":
        doc["dataset_version"] = 2
    data = b"invalid" if fault == "json" else json.dumps(doc).encode()
    digest = "0" * 64 if fault == "digest" else sha256(data).hexdigest()
    assert dataset_completeness(data, digest, request) == 0
