"""Ask a bounded question about a local incident and retrieve investigation history."""

import argparse
import json
import sys
from uuid import UUID

from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.core.logging import configure_logging
from datapulse.modules.investigation.public import InvestigationService
from datapulse.workflows.investigate import investigate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("ask")
    ask.add_argument("incident_id", type=UUID)
    ask.add_argument("--question", help="Omit to read the question from standard input")
    show = commands.add_parser("show")
    show.add_argument("investigation_id", type=UUID)
    history = commands.add_parser("list")
    history.add_argument("--incident-id", type=UUID)
    history.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    database = None
    try:
        settings = Settings()
        if settings.environment == "production":
            raise ValueError("Hosted investigation requires the identity phase")
        configure_logging(settings.log_level)
        database = Database(settings)
        database.check()
        service = InvestigationService(database)
        if args.command == "ask":
            question = args.question if args.question is not None else sys.stdin.read(1001)
            result = investigate(database, settings, args.incident_id, question).model_dump(
                mode="json"
            )
        elif args.command == "show":
            result = service.get(args.investigation_id).model_dump(mode="json")
        else:
            result = {"investigations": service.recent(args.incident_id, args.limit)}
        print(json.dumps(result, sort_keys=True))
    except Exception:
        raise SystemExit(
            "Investigation command failed; check scope, configuration, migrations "
            "and dependency health."
        ) from None
    finally:
        if database:
            database.close()


if __name__ == "__main__":
    main()
