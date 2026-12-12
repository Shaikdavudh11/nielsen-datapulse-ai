from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.modules.reporting.public import (
    CostResource,
    CostSnapshot,
    ReportingService,
    TimeWindow,
    analyse_costs,
    simulated_cost_snapshot,
)
from datapulse.modules.telemetry.public import ReliabilitySnapshot, evaluate


def snapshot(**changes):
    now = datetime(2026, 12, 13, tzinfo=UTC)
    values = dict(
        observed_at=now,
        group="reporting-demo",
        job_id=uuid4(),
        coverage_start=now - timedelta(seconds=600),
        heartbeat_at=now,
        consumer_running=True,
        lag=1500,
        last_processed_at=now - timedelta(seconds=420),
        failed=False,
        schema_drift=0,
        duplicates=1,
        missing=2,
        stored_in_window=12,
        completeness=0.9,
    )
    values.update(changes)
    return ReliabilitySnapshot(**values)


def test_pipeline_freshness_and_quality_reports_are_exportable() -> None:
    service = ReportingService()
    observed = snapshot()
    reports = [
        service.pipeline_health_report(observed, evaluate(observed, ReliabilityPolicy())),
        service.data_freshness_report(observed),
        service.data_quality_report(observed),
    ]
    bundle = service.bundle(reports)
    exported = service.export(bundle, "markdown")
    assert "Pipeline Health Report" in exported
    assert "Data Freshness Report" in exported
    assert "Cost" not in exported
    assert service.export(reports[0], "json").startswith("{")


def test_simulated_finops_report_is_disclosed_and_not_an_actual_bill() -> None:
    report = ReportingService().cost_optimization_report(
        simulated_cost_snapshot(datetime(2026, 12, 13, tzinfo=UTC))
    )
    assert report.simulated is True and report.source == "simulation"
    assert "not an actual AWS bill" in report.summary
    assert report.sections[0].metrics["actual_bill"] is False


def test_cost_analysis_flags_idle_growth_expensive_and_unexpected_consumption() -> None:
    findings = analyse_costs(simulated_cost_snapshot(datetime(2026, 12, 13, tzinfo=UTC)))
    categories = {finding.category for finding in findings}
    assert {
        "idle_resource",
        "storage_growth",
        "expensive_workload",
        "unexpected_consumption",
    } <= categories


def test_simulated_cost_snapshot_cannot_be_marked_as_actual_bill() -> None:
    now = datetime(2026, 12, 13, tzinfo=UTC)
    with pytest.raises(ValueError):
        CostSnapshot(
            window=TimeWindow(start=now - timedelta(days=1), end=now),
            source="simulation",
            actual_bill=True,
            generated_at=now,
            resources=(),
        )


def test_no_threshold_crossing_produces_utilisation_guidance() -> None:
    now = datetime(2026, 12, 13, tzinfo=UTC)
    findings = analyse_costs(
        CostSnapshot(
            window=TimeWindow(start=now - timedelta(hours=1), end=now),
            source="aws_cost_explorer",
            actual_bill=True,
            generated_at=now,
            resources=(
                CostResource(
                    resource_id="aws/demo/worker",
                    resource_type="compute",
                    workload="worker",
                    environment="demo",
                    hourly_cost=Decimal("0.10"),
                    utilisation_percent=Decimal("50"),
                ),
            ),
        )
    )
    assert len(findings) == 1
    assert findings[0].category == "utilisation"
