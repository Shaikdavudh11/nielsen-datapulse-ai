"""Ask a bounded question about a local incident and retrieve investigation history."""

import argparse
import json
import sys
from typing import Any
from uuid import UUID

from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.core.logging import configure_logging
from datapulse.modules.catalog.public import DependencyGraph, GraphService, default_graph
from datapulse.modules.investigation.public import InvestigationService
from datapulse.workflows.investigate import investigate
from datapulse.workflows.root_cause import analyze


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
    analysis = commands.add_parser("analyze")
    analysis.add_argument("incident_id", type=UUID)
    analysis.add_argument("--graph-version", type=int, default=1)
    commands.add_parser("graph-init")
    commands.add_parser("graph-register")
    graph_show = commands.add_parser("graph-show")
    graph_show.add_argument("--version", type=int, default=1)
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
        result: dict[str, Any]
        if args.command in {"graph-init", "graph-register", "graph-show"}:
            graphs = GraphService(database)
            if args.command == "graph-show":
                graph = graphs.get(args.version)
            else:
                if args.command == "graph-init":
                    graph = default_graph()
                else:
                    raw = sys.stdin.read(65537)
                    if len(raw.encode()) > 65536:
                        raise ValueError("Graph input exceeds budget")
                    graph = DependencyGraph.model_validate_json(raw)
                graphs.register(graph)
            result = {"graph": graph.canonical(), "digest": graph.digest()}
        elif args.command == "analyze":
            result = analyze(database, settings, args.incident_id, args.graph_version).model_dump(
                mode="json"
            )
        elif args.command == "ask":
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
