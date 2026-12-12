from unittest.mock import Mock, patch

import pytest

from datapulse.adapters.kafka import DeliveryFailure, KafkaPublisher
from datapulse.core.config import Settings


@pytest.mark.parametrize("failed,pending", [(False, 0), (True, 0), (False, 1)])
def test_publisher_requires_delivery_ack(failed, pending):
    with patch("datapulse.adapters.kafka.Producer") as factory:
        client = Mock()
        factory.return_value = client

        def produce(topic, *, key, value, on_delivery):
            on_delivery("failure" if failed else None, None)

        client.produce.side_effect = produce
        client.flush.return_value = pending
        publisher = KafkaPublisher(Settings(kafka_bootstrap_servers="localhost:19092"))
        if failed or pending:
            with pytest.raises(DeliveryFailure):
                publisher.publish("topic", b"key", b"{}")
        else:
            publisher.publish("topic", b"key", b"{}")
        assert factory.call_args.args[0]["enable.idempotence"]
        assert factory.call_args.args[0]["acks"] == "all"
