"""Real, bounded synthetic acceptance check for an already running local stack."""

import json
from datetime import UTC, datetime
from hashlib import sha256
from time import monotonic, sleep
from uuid import uuid4

from confluent_kafka import Consumer, TopicPartition
from minio.error import S3Error
from sqlalchemy import select

from datapulse.adapters.kafka import KafkaPublisher, client_config
from datapulse.adapters.objects import ObjectStore
from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.modules.simulation.public import generate_events
from datapulse.modules.telemetry.contracts import DLQ_TOPIC, TOPIC
from datapulse.modules.telemetry.etl import DatasetRequest, EventRef
from datapulse.modules.telemetry.jobs import JobRepository
from datapulse.modules.telemetry.models import Receipt
from datapulse.modules.telemetry.processing import DatasetService
from datapulse.modules.telemetry.repository import TelemetryRepository


def verify() -> None:
    settings = Settings()
    database = Database(settings)
    repository = TelemetryRepository(database)
    objects = ObjectStore(settings)
    publisher = KafkaPublisher(settings)
    seed = uuid4().int % 1000000000
    events = generate_events(20, seed, datetime.now(UTC))
    ids = [event.event_id for event in events]
    reader = Consumer(
        {
            **client_config(settings),
            "group.id": f"verify-{uuid4()}",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        }
    )
    offset_reader = Consumer(
        {**client_config(settings), "group.id": settings.kafka_group, "enable.auto.commit": False}
    )
    try:
        reader.subscribe([DLQ_TOPIC])
        for event in events:
            publisher.publish(TOPIC, event.source_id.encode(), event.model_dump_json().encode())
        deadline = monotonic() + 60
        rows = []
        while monotonic() < deadline:
            with database.transaction() as session:
                rows = list(session.scalars(select(Receipt).where(Receipt.event_id.in_(ids))))
            if len(rows) == 20 and all(row.state == "stored" for row in rows):
                break
            sleep(0.25)
        assert len(rows) == 20 and all(row.state == "stored" for row in rows), (
            "Processing timed out"
        )
        before = {row.event_id: objects.get(row.object_key) for row in rows}
        for payload in before.values():
            data = json.loads(payload)
            assert data["synthetic"] is True and data["schema_version"] == 1
            assert datetime.fromisoformat(data["processing_timestamp"]).tzinfo
        replay = events[0]
        publisher.publish(TOPIC, replay.source_id.encode(), replay.model_dump_json().encode())
        conflict = replay.model_copy(update={"content_id": "synthetic-content-999999"})
        invalid = b"invalid-synthetic-canary"
        bad = [invalid, conflict.model_dump_json().encode()]
        for payload in bad:
            publisher.publish(TOPIC, replay.source_id.encode(), payload)
        expected = {sha256(payload).hexdigest() for payload in bad}
        seen: set[str] = set()
        deadline = monotonic() + 60
        while monotonic() < deadline and seen != expected:
            message = reader.poll(1)
            if message and not message.error():
                letter = json.loads(message.value() or b"{}")
                assert "payload" not in letter
                if letter["payload_sha256"] in expected:
                    assert letter["reason"] in {"invalid_message", "event_conflict"}
                    seen.add(letter["payload_sha256"])
        assert seen == expected, "DLQ acknowledgement not observed"
        deadline = monotonic() + 30
        while monotonic() < deadline:
            committed = offset_reader.committed(
                [TopicPartition(TOPIC, p) for p in range(3)], timeout=5
            )
            lag = sum(
                max(0, offset_reader.get_watermark_offsets(p, timeout=5)[1] - max(0, p.offset))
                for p in committed
            )
            if lag == 0:
                break
            sleep(0.25)
        assert lag == 0, "Consumer did not commit all processed/DLQ offsets"
        with database.transaction() as session:
            rows = list(session.scalars(select(Receipt).where(Receipt.event_id.in_(ids))))
        assert len(rows) == 20
        assert {row.event_id: objects.get(row.object_key) for row in rows} == before
        deadline = monotonic() + 15
        while repository.health(settings.kafka_group).status != "ok" and monotonic() < deadline:
            sleep(0.25)
        assert repository.health(settings.kafka_group).status == "ok"
        try:
            objects.client.make_bucket(f"unauthorised-{uuid4().hex}")
        except S3Error as error:
            assert error.code == "AccessDenied"
        else:
            raise AssertionError("Runtime object credentials must not create buckets")
        jobs = JobRepository(database)
        request = DatasetRequest(
            job_id=uuid4(),
            events=[EventRef(source_id=e.source_id, event_id=e.event_id) for e in events],
        )
        jobs.submit(request)
        service = DatasetService(jobs, objects)
        result = service.run(request.job_id)
        assert result["state"] == "completed", result["history"]
        dataset = objects.get(result["output_key"])
        assert sha256(dataset).hexdigest() == result["output_digest"]
        document = json.loads(dataset)
        assert document["completeness"] == {"expected": 20, "actual": 20, "aggregated": 20}
        assert sum(row["total"] for row in document["rows"]) == 20
        assert [h["state"] for h in result["history"]] == ["pending", "running", "completed"]
        assert service.run(request.job_id) == result
        print(json.dumps({"job_id": str(request.job_id), "dataset_key": result["output_key"]}))
        print(
            "PASS: 20 synthetic events delivered, processed, stored and retrieved; "
            "replay preserved objects; two failures reached redacted DLQ; offsets committed; "
            "consumer healthy; runtime bucket creation denied; "
            "20-event ETL dataset published with verified digest, counts and job history."
        )
    finally:
        reader.close()
        offset_reader.close()
        database.close()


if __name__ == "__main__":
    verify()
