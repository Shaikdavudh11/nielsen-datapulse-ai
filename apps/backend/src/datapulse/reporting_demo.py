"""Generate synthetic operational and FinOps reports without external billing access."""

import argparse
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.modules.reporting.public import ReportingService, simulated_cost_snapshot
from datapulse.modules.telemetry.public import ReliabilitySnapshot, evaluate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args()
    now = datetime(2026, 12, 13, tzinfo=UTC)
    snapshot = ReliabilitySnapshot(
        observed_at=now,
        group="reporting-demo",
        job_id=uuid4(),
        coverage_start=now - timedelta(seconds=600),
        heartbeat_at=now,
        consumer_running=True,
        lag=1750,
        last_processed_at=now - timedelta(seconds=420),
        failed=False,
        schema_drift=0,
        duplicates=2,
        missing=5,
        stored_in_window=24,
        completeness=0.92,
    )
    service = ReportingService()
    reports = [
        service.pipeline_health_report(snapshot, evaluate(snapshot, ReliabilityPolicy())),
        service.data_freshness_report(snapshot),
        service.data_quality_report(snapshot),
        service.cost_optimization_report(simulated_cost_snapshot(now)),
    ]
    bundle = service.bundle(reports)
    if args.format == "markdown":
        print(service.export(bundle, "markdown"))
    else:
        print(json.dumps(bundle.model_dump(mode="json"), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
