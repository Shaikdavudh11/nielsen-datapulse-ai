"""Evaluate local pipeline evidence and inspect incidents using runtime credentials."""

import argparse
import json
from uuid import UUID

from datapulse.adapters.objects import ObjectStore
from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.core.logging import configure_logging
from datapulse.modules.incidents.public import IncidentService
from datapulse.modules.telemetry.public import collect_snapshot


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    evaluation = commands.add_parser(
        "evaluate", help="Collect evidence and persist eight rule results"
    )
    evaluation.add_argument("--job-id", type=UUID)
    listing = commands.add_parser("list", help="Show the latest incident episodes")
    listing.add_argument("--status", choices=("open", "resolved"))
    listing.add_argument("--limit", type=int, default=50)
    history = commands.add_parser("history", help="Show up to 100 latest events for an episode")
    history.add_argument("incident_id", type=UUID)
    args = parser.parse_args()
    database = None
    try:
        settings = Settings()
        if settings.environment == "production":
            raise ValueError("Hosted operation requires the identity/security phase")
        configure_logging(settings.log_level)
        database = Database(settings)
        database.check()
        if args.command == "evaluate":
            objects = ObjectStore(settings) if settings.object_endpoint and args.job_id else None
            snapshot = collect_snapshot(
                database, settings.kafka_group, settings.reliability, args.job_id, objects
            )
            with database.transaction() as session:
                result = (
                    IncidentService(session)
                    .evaluate(snapshot, settings.reliability)
                    .model_dump(mode="json")
                )
        elif args.command == "list":
            with database.transaction() as session:
                result = {
                    "incidents": [
                        i.model_dump(mode="json")
                        for i in IncidentService(session).list_incidents(args.limit, args.status)
                    ]
                }
        else:
            with database.transaction() as session:
                result = {"events": IncidentService(session).history(args.incident_id)}
        print(json.dumps(result, sort_keys=True))
    except Exception:
        raise SystemExit(
            "Reliability command failed; check configuration, IDs, migrations "
            "and dependency health."
        ) from None
    finally:
        if database:
            database.close()


if __name__ == "__main__":
    main()
