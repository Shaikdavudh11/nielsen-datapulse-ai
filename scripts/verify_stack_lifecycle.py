"""Stop/restart only the project fixture stack and verify persistent data is unchanged."""

import json
import subprocess

from local_stack import ENV, ROOT

SNAPSHOT = """
import json
from hashlib import sha256
from confluent_kafka import Consumer, TopicPartition
from sqlalchemy import select
from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.adapters.kafka import client_config
from datapulse.adapters.objects import ObjectStore
from datapulse.modules.telemetry.models import Receipt
from datapulse.modules.telemetry.contracts import TOPIC, DLQ_TOPIC
s=Settings()
db=Database(s)
objects=ObjectStore(s)
c=Consumer({**client_config(s), 'group.id':s.kafka_group, 'enable.auto.commit':False})
try:
    with db.transaction() as session:
        rows=list(session.scalars(select(Receipt).where(Receipt.state=='stored')))
    assert rows, 'Run the streaming verification first'
    data={row.object_key:sha256(objects.get(row.object_key)).hexdigest() for row in rows}
    offsets=[p.offset for p in c.committed([TopicPartition(TOPIC,i) for i in range(3)],timeout=5)]
    ends={topic:[c.get_watermark_offsets(TopicPartition(topic,i),timeout=5)[1]
                 for i in range(3)] for topic in (TOPIC,DLQ_TOPIC)}
    print(json.dumps(dict(objects=data,offsets=offsets,ends=ends),sort_keys=True))
finally:
    c.close()
    db.close()
"""


def main():
    base = [
        "docker",
        "compose",
        "--project-name",
        "nielsen-datapulse-ai",
        "--env-file",
        str(ENV),
        "-f",
        str(ROOT / "infrastructure/docker/compose.yaml"),
    ]

    def snapshot():
        result = subprocess.run(
            base + ["exec", "-T", "api", "python", "-c", SNAPSHOT],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        return json.loads(result.stdout)

    before = snapshot()
    subprocess.run(base + ["down"], cwd=ROOT, check=True)
    subprocess.run(base + ["up", "-d", "--wait", "--wait-timeout", "180"], cwd=ROOT, check=True)
    assert snapshot() == before, "Stored objects or Kafka offsets changed across restart"
    print(
        "PASS: PostgreSQL receipts, MinIO object hashes, Kafka records and committed offsets "
        "survived Compose down/up with volumes preserved."
    )


if __name__ == "__main__":
    main()
