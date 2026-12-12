from datetime import datetime, timedelta
from random import Random
from uuid import NAMESPACE_URL, uuid5

from datapulse.modules.telemetry.public import AudienceEvent


def generate_events(count: int, seed: int, start: datetime) -> list[AudienceEvent]:
    if not 1 <= count <= 10000 or start.tzinfo is None:
        raise ValueError("Require 1-10000 events and an aware start timestamp")
    random = Random(seed)
    return [
        AudienceEvent(
            schema_version=1,
            synthetic=True,
            event_id=uuid5(NAMESPACE_URL, f"datapulse:{seed}:{start.isoformat()}:{index}"),
            source_id=f"synthetic-source-{random.randrange(4)}",
            content_id=f"synthetic-content-{random.randrange(100)}",
            event_type=random.choice(["play", "pause", "complete"]),
            event_timestamp=start + timedelta(seconds=index),
        )
        for index in range(count)
    ]
