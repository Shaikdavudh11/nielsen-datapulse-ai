from datetime import UTC, datetime
from unittest.mock import Mock

import pytest

from datapulse.modules.simulation.public import generate_events
from datapulse.modules.telemetry.contracts import EventConflict
from datapulse.modules.telemetry.service import RecordProcessor
from datapulse.streaming import process_message


def setup():
    receipts, objects, publisher, wait = Mock(), Mock(), Mock(), Mock()
    receipts.reserve.return_value = ("processed/key.json", b"{}")
    processor = RecordProcessor(receipts, objects, publisher, wait)
    message = Mock()
    message.value.return_value = (
        generate_events(1, 1, datetime.now(UTC))[0].model_dump_json().encode()
    )
    message.topic.return_value = "input"
    message.partition.return_value = 0
    message.offset.return_value = 4
    return receipts, objects, publisher, wait, processor, message


def test_durable_processing_before_commit():
    receipts, objects, publisher, wait, processor, message = setup()
    consumer = Mock()
    order = Mock()
    order.attach_mock(objects, "objects")
    order.attach_mock(receipts, "receipts")
    order.attach_mock(consumer, "consumer")
    assert process_message(consumer, processor, message) == "processed"
    assert [call[0] for call in order.mock_calls] == [
        "receipts.reserve",
        "objects.put",
        "receipts.mark_stored",
        "consumer.commit",
    ]
    publisher.publish.assert_not_called()


def test_transient_retries_preserve_offset_on_exhaustion():
    receipts, objects, publisher, wait, processor, message = setup()
    objects.put.side_effect = TimeoutError()
    consumer = Mock()
    with pytest.raises(TimeoutError):
        process_message(consumer, processor, message)
    assert objects.put.call_count == 3
    assert wait.call_count == 2
    consumer.commit.assert_not_called()
    receipts.mark_stored.assert_not_called()
    publisher.publish.assert_not_called()


def test_transient_retry_recovers():
    receipts, objects, publisher, wait, processor, message = setup()
    objects.put.side_effect = [TimeoutError(), None]
    consumer = Mock()
    process_message(consumer, processor, message)
    assert objects.put.call_count == 2
    consumer.commit.assert_called_once()


@pytest.mark.parametrize("payload", [b"private-canary-invalid", b"", b"x" * 65537])
def test_invalid_input_goes_to_redacted_dlq_before_commit(payload):
    receipts, objects, publisher, wait, processor, message = setup()
    message.value.return_value = payload
    consumer = Mock()
    process_message(consumer, processor, message)
    letter = publisher.publish.call_args.args[2]
    assert b"private-canary" not in letter
    assert b"invalid_message" in letter
    receipts.reserve.assert_not_called()
    consumer.commit.assert_called_once_with(message=message, asynchronous=False)


def test_dlq_failure_does_not_advance_offset():
    receipts, objects, publisher, wait, processor, message = setup()
    message.value.return_value = b"bad"
    publisher.publish.side_effect = TimeoutError()
    consumer = Mock()
    with pytest.raises(TimeoutError):
        process_message(consumer, processor, message)
    consumer.commit.assert_not_called()


def test_conflict_is_quarantined_without_overwriting():
    receipts, objects, publisher, wait, processor, message = setup()
    receipts.reserve.side_effect = EventConflict()
    assert process_message(Mock(), processor, message) == "rejected"
    objects.put.assert_not_called()
    assert b"event_conflict" in publisher.publish.call_args.args[2]
