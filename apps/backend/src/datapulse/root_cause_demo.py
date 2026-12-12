"""Run three pure synthetic RCA scenarios without a database, network or infrastructure."""

import argparse
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

from datapulse.core.root_cause_config import RootCausePolicy
from datapulse.modules.catalog.public import default_graph
from datapulse.modules.investigation.root_cause import correlate
from datapulse.modules.simulation.public import SCENARIOS, root_cause_scenario


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--full", action="store_true", help="Print full evidence and report documents"
    )
    args = parser.parse_args()
    anchor, job = datetime(2026, 12, 13, tzinfo=UTC), UUID(int=1)
    reports = []
    for name in SCENARIOS:
        result = correlate(
            default_graph(),
            root_cause_scenario(name, anchor, "demo", job),
            "etl",
            "demo",
            job,
            anchor,
            anchor + timedelta(seconds=100),
            RootCausePolicy(),
        )
        reports.append(
            dict(
                scenario=name,
                origin=result.origin,
                assessment=result.assessment,
                leading_hypothesis=result.ranked_causes[0].model_dump(mode="json"),
                related_failures=result.related_failures,
                downstream_impact=result.impact.model_dump(mode="json"),
                **({"report": result.model_dump(mode="json")} if args.full else {}),
            )
        )
    print(
        json.dumps(
            {
                "verification": "Synthetic fixtures only; no infrastructure modified",
                "scenarios": reports,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
