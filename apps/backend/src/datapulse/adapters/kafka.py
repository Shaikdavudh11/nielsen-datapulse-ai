"""Kafka protocol adapter, shared by the same backend's process modes."""

from typing import Any

from confluent_kafka import KafkaError, Producer
from confluent_kafka.admin import AdminClient, ConfigResource, NewTopic  # type: ignore[attr-defined]

from datapulse.core.config import Settings


class DeliveryFailure(Exception):
    pass


def client_config(settings: Settings) -> dict[str, Any]:
    if not settings.kafka_bootstrap_servers:
        raise ValueError("Kafka bootstrap servers are required")
    return {
        "bootstrap.servers": settings.kafka_bootstrap_servers,
        "client.id": "datapulse",
        "log_level": 0,
        "socket.timeout.ms": 5000,
        "allow.auto.create.topics": False,
    }


class KafkaPublisher:
    def __init__(self, settings: Settings) -> None:
        self.client = Producer(
            {
                **client_config(settings),
                "enable.idempotence": True,
                "acks": "all",
                "delivery.timeout.ms": 10000,
                "queue.buffering.max.messages": 1000,
            }
        )

    def publish(self, topic: str, key: bytes, value: bytes) -> None:
        errors: list[object] = []
        delivered: list[bool] = []

        def callback(error: object, message: object) -> None:
            if error:
                errors.append(error)
            delivered.append(True)

        self.client.produce(topic, key=key, value=value, on_delivery=callback)
        pending = self.client.flush(12)
        if pending or errors or not delivered:
            raise DeliveryFailure("Broker did not acknowledge delivery")


def ensure_topics(settings: Settings, names: tuple[str, ...]) -> None:
    admin = AdminClient(client_config(settings))
    config = {"retention.ms": "604800000", "cleanup.policy": "delete", "max.message.bytes": "65536"}
    futures = admin.create_topics(
        [NewTopic(name, 3, 1, config=config) for name in names], request_timeout=15
    )
    for future in futures.values():
        try:
            future.result()
        except Exception as error:
            if not error.args or error.args[0].code() != KafkaError.TOPIC_ALREADY_EXISTS:
                raise
    metadata = admin.list_topics(timeout=10)
    for name in names:
        partitions = metadata.topics[name].partitions
        if len(partitions) != 3 or any(len(p.replicas) != 1 for p in partitions.values()):
            raise ValueError("Existing topic partition/replication configuration differs")
        resource = ConfigResource(ConfigResource.Type.TOPIC, name)
        actual = admin.describe_configs([resource], request_timeout=10)[resource].result()
        if any(actual[key].value != value for key, value in config.items()):
            raise ValueError("Existing topic configuration differs; review explicitly")
