"""Consumer composition root; a process mode of the one backend application."""

import logging
import signal
from time import monotonic
from typing import Any

from confluent_kafka import Consumer, KafkaError, KafkaException

from datapulse.adapters.kafka import KafkaPublisher, client_config
from datapulse.adapters.objects import ObjectStore
from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.core.logging import configure_logging
from datapulse.core.observability import Observability
from datapulse.modules.telemetry.contracts import TOPIC
from datapulse.modules.telemetry.evidence import EvidenceRepository
from datapulse.modules.telemetry.repository import TelemetryRepository
from datapulse.modules.telemetry.service import RecordProcessor

logger = logging.getLogger("datapulse.consumer")


def process_message(consumer: Any, processor: RecordProcessor, message: Any) -> str:
    result = processor.process(
        message.value() or b"", message.topic(), message.partition(), message.offset()
    )
    consumer.commit(message=message, asynchronous=False)
    return result


def consume(settings: Settings) -> None:
    configure_logging(settings.log_level)
    observer = Observability(settings.otlp_logs_endpoint)
    database = Database(settings)
    repository = TelemetryRepository(database)
    processor = RecordProcessor(
        repository,
        ObjectStore(settings),
        KafkaPublisher(settings),
        evidence=EvidenceRepository(database),
    )
    consumer = Consumer(
        {
            **client_config(settings),
            "group.id": settings.kafka_group,
            "enable.auto.commit": False,
            "enable.auto.offset.store": False,
            "auto.offset.reset": "earliest",
            "enable.partition.eof": True,
            "session.timeout.ms": 10000,
            "max.poll.interval.ms": 300000,
        }
    )
    stopping = False

    def stop(signum: int, frame: Any) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    processed = rejected = 0
    last_check = 0.0
    status = "stopped"
    try:
        logger.info("consumer.started")
        consumer.subscribe([TOPIC])
        while not stopping:
            message = consumer.poll(1)
            if message is not None:
                error = message.error()
                if error and error.code() != KafkaError._PARTITION_EOF:
                    raise KafkaException(error)
                if not error:
                    result = process_message(consumer, processor, message)
                    processed += result == "processed"
                    rejected += result == "rejected"
            if monotonic() - last_check >= 5:
                metadata = consumer.list_topics(TOPIC, timeout=3)
                if metadata.topics[TOPIC].error:
                    raise RuntimeError("Broker topic unavailable")
                assigned = consumer.assignment()
                lag = 0
                committed = consumer.committed(assigned, timeout=3) if assigned else []
                for partition in committed:
                    low, high = consumer.get_watermark_offsets(partition, timeout=3)
                    lag += max(0, high - (partition.offset if partition.offset >= 0 else low))
                repository.heartbeat(
                    settings.kafka_group,
                    "running",
                    len(assigned),
                    lag if assigned else None,
                    processed,
                    rejected,
                )
                last_check = monotonic()
    except Exception:
        status = "failed"
        logger.error("consumer.failed", extra={"group": settings.kafka_group})
        raise RuntimeError(
            "Consumer stopped; input offset was not advanced for failed work"
        ) from None
    finally:
        try:
            repository.heartbeat(settings.kafka_group, status, 0, None, processed, rejected)
        except Exception:
            logger.error("consumer.heartbeat_failed")
        consumer.close()
        database.close()
        logger.info("consumer.stopped")
        observer.close()
