from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from datapulse.modules.reporting.contracts import (
    CostFinding,
    CostResource,
    CostSnapshot,
    ReportDocument,
    ReportSection,
    TimeWindow,
)

IDLE_UTILISATION = Decimal("10")
EXPENSIVE_HOURLY_COST = Decimal("1.00")
STORAGE_GROWTH_GIB = Decimal("25")
UNEXPECTED_REQUESTS = 1_000_000


def simulated_cost_snapshot(now: datetime | None = None) -> CostSnapshot:
    observed = (now or datetime.now(UTC)).astimezone(UTC)
    return CostSnapshot(
        window=TimeWindow(start=observed - timedelta(days=1), end=observed),
        source="simulation",
        actual_bill=False,
        generated_at=observed,
        resources=(
            CostResource(
                resource_id="demo/consumer",
                resource_type="compute",
                workload="consumer",
                environment="demo",
                hourly_cost=Decimal("0.42"),
                utilisation_percent=Decimal("4.0"),
                tags={"source": "simulation"},
            ),
            CostResource(
                resource_id="demo/minio/audience",
                resource_type="storage",
                workload="dataset-storage",
                environment="demo",
                hourly_cost=Decimal("0.18"),
                utilisation_percent=None,
                storage_gib=Decimal("180"),
                storage_growth_gib=Decimal("31"),
                tags={"source": "simulation"},
            ),
            CostResource(
                resource_id="demo/root-cause-worker",
                resource_type="compute",
                workload="investigation",
                environment="demo",
                hourly_cost=Decimal("1.27"),
                utilisation_percent=Decimal("62.5"),
                requests=1250,
                tags={"source": "simulation"},
            ),
            CostResource(
                resource_id="demo/loki",
                resource_type="observability",
                workload="observability",
                environment="demo",
                hourly_cost=Decimal("0.33"),
                utilisation_percent=Decimal("78.0"),
                requests=1_500_000,
                tags={"source": "simulation"},
            ),
        ),
    )


def analyse_costs(snapshot: CostSnapshot) -> tuple[CostFinding, ...]:
    findings: list[CostFinding] = []
    for resource in snapshot.resources:
        estimated = resource.hourly_cost * Decimal("24")
        if (
            resource.utilisation_percent is not None
            and resource.utilisation_percent < IDLE_UTILISATION
        ):
            findings.append(
                CostFinding(
                    category="idle_resource",
                    severity="warning",
                    resource_id=resource.resource_id,
                    workload=resource.workload,
                    estimated_cost=estimated,
                    detail=(
                        f"{resource.workload} utilisation is "
                        f"{resource.utilisation_percent}% over the report window."
                    ),
                    recommendation="Review scale or scheduling before leaving capacity allocated.",
                )
            )
        if (
            resource.storage_growth_gib is not None
            and resource.storage_growth_gib > STORAGE_GROWTH_GIB
        ):
            findings.append(
                CostFinding(
                    category="storage_growth",
                    severity="warning",
                    resource_id=resource.resource_id,
                    workload=resource.workload,
                    estimated_cost=estimated,
                    detail=(
                        f"{resource.workload} storage grew by "
                        f"{resource.storage_growth_gib} GiB in the report window."
                    ),
                    recommendation="Review retention, compaction and stale object cleanup policy.",
                )
            )
        if resource.hourly_cost >= EXPENSIVE_HOURLY_COST:
            findings.append(
                CostFinding(
                    category="expensive_workload",
                    severity="critical",
                    resource_id=resource.resource_id,
                    workload=resource.workload,
                    estimated_cost=estimated,
                    detail=f"{resource.workload} has the highest estimated hourly cost.",
                    recommendation="Check whether the workload can run on a smaller profile.",
                )
            )
        if resource.requests is not None and resource.requests > UNEXPECTED_REQUESTS:
            findings.append(
                CostFinding(
                    category="unexpected_consumption",
                    severity="warning",
                    resource_id=resource.resource_id,
                    workload=resource.workload,
                    estimated_cost=estimated,
                    detail=f"{resource.workload} processed {resource.requests} requests.",
                    recommendation="Compare request volume with incident and telemetry timelines.",
                )
            )
    if not findings:
        findings.append(
            CostFinding(
                category="utilisation",
                severity="info",
                resource_id="aggregate",
                workload="all",
                estimated_cost=sum(
                    (resource.hourly_cost * Decimal("24") for resource in snapshot.resources),
                    Decimal("0"),
                ),
                detail="No idle, growth or high-cost simulated resources crossed thresholds.",
                recommendation="Keep collecting observed utilisation before making changes.",
            )
        )
    return tuple(findings)


def cost_optimization_report(snapshot: CostSnapshot) -> ReportDocument:
    findings = analyse_costs(snapshot)
    total = sum(
        (resource.hourly_cost * Decimal("24") for resource in snapshot.resources), Decimal("0")
    )
    simulated = snapshot.source == "simulation"
    disclosure = (
        "Simulated cost estimate only; this is not an actual AWS bill."
        if simulated
        else "Cost report generated from configured billing source."
    )
    return ReportDocument(
        report_id=_stable_report_id("cost_optimization", snapshot.generated_at.isoformat()),
        kind="cost_optimization",
        title="Cost Optimisation Report",
        generated_at=snapshot.generated_at,
        window=snapshot.window,
        source="simulation" if simulated else "observed",
        simulated=simulated,
        summary=f"{disclosure} Estimated window cost is {snapshot.currency} {total:.6f}.",
        sections=(
            ReportSection(
                title="Cost Findings",
                findings=tuple(f"{finding.severity}: {finding.detail}" for finding in findings),
                metrics={
                    "resource_count": len(snapshot.resources),
                    "estimated_window_cost": float(total),
                    "actual_bill": snapshot.actual_bill,
                    "source": snapshot.source,
                },
                limitations=(
                    ("Simulated estimates are planning signals, not invoices.",)
                    if simulated
                    else ()
                ),
            ),
            ReportSection(
                title="Recommendations",
                findings=tuple(finding.recommendation for finding in findings),
            ),
        ),
    )


def _stable_report_id(kind: str, key: str) -> UUID:
    from uuid import NAMESPACE_URL, uuid5

    return uuid5(NAMESPACE_URL, f"datapulse:report:{kind}:{key}")
