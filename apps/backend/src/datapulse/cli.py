"""Operator commands for the synthetic local application. No HTTP mutation surface."""

import argparse
from datetime import datetime

from datapulse.adapters.kafka import KafkaPublisher, ensure_topics
from datapulse.core.config import Settings
from datapulse.modules.simulation.public import generate_events
from datapulse.modules.telemetry.contracts import DLQ_TOPIC, TOPIC
from datapulse.streaming import consume


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["topics", "generate", "consume"])
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--start", default="2026-01-01T00:00:00+00:00")
    args = parser.parse_args()
    try:
        settings = Settings()
        if args.command == "topics":
            ensure_topics(settings, (TOPIC, DLQ_TOPIC))
        elif args.command == "consume":
            consume(settings)
        else:
            events = generate_events(args.count, args.seed, datetime.fromisoformat(args.start))
            publisher = KafkaPublisher(settings)
            for event in events:
                publisher.publish(TOPIC, event.source_id.encode(), event.model_dump_json().encode())
            print(f"Published {len(events)} synthetic events with broker acknowledgement.")
    except Exception:
        raise SystemExit(
            "Streaming command failed; inspect dependency health and configuration."
        ) from None


if __name__ == "__main__":
    main()
