"""Explicit synthetic observations, never presented as live Nielsen infrastructure."""

from datetime import datetime, timedelta
from uuid import UUID

from datapulse.modules.telemetry.public import KINDS, Coverage, Signal, SignalBundle

SCENARIOS = ("consumer-oom", "consumer-image-pull", "broker-scheduling")


def root_cause_scenario(name: str, anchor: datetime, group: str, job_id: UUID) -> SignalBundle:
    if name not in SCENARIOS:
        raise ValueError("Unknown synthetic root cause scenario")
    entries = [
        dict(
            component="consumer",
            kind="kafka_status",
            code="lag_high",
            seconds=-10,
            value=1500.0,
            threshold=1000.0,
            unit="records",
        ),
        dict(component="etl", kind="etl_history", code="input_missing", seconds=0, job_id=job_id),
        dict(
            component="dataset",
            kind="metric",
            code="dataset_incomplete",
            seconds=10,
            value=0.5,
            threshold=1.0,
            unit="ratio",
            job_id=job_id,
        ),
    ]
    if name == "consumer-oom":
        entries.extend(
            [
                dict(
                    component="consumer", kind="deployment", code="deployment_changed", seconds=-80
                ),
                dict(
                    component="consumer",
                    kind="metric",
                    code="memory_high",
                    seconds=-40,
                    value=0.97,
                    threshold=0.9,
                    unit="ratio",
                ),
                dict(component="consumer", kind="kubernetes_event", code="oom_killed", seconds=-30),
                dict(component="consumer", kind="log", code="consumer_failed", seconds=-25),
            ]
        )
    elif name == "consumer-image-pull":
        entries.extend(
            [
                dict(
                    component="consumer", kind="deployment", code="deployment_changed", seconds=-80
                ),
                dict(
                    component="consumer",
                    kind="kubernetes_event",
                    code="image_pull_failed",
                    seconds=-50,
                ),
                dict(component="consumer", kind="log", code="consumer_failed", seconds=-25),
            ]
        )
    else:
        entries.extend(
            [
                dict(
                    component="kafka",
                    kind="kubernetes_event",
                    code="failed_scheduling",
                    seconds=-60,
                ),
                dict(
                    component="kafka", kind="kafka_status", code="broker_probe_failed", seconds=-40
                ),
                dict(component="consumer", kind="log", code="consumer_failed", seconds=-25),
            ]
        )
    signals = []
    for entry in entries:
        seconds = entry.pop("seconds")
        signals.append(
            Signal.model_validate(
                dict(
                    **entry,
                    observed_at=anchor + timedelta(seconds=int(str(seconds))),
                    collected_at=anchor + timedelta(seconds=100),
                    group=group,
                    reference="simulation:" + name,
                    origin="simulation",
                )
            )
        )
    return SignalBundle(
        signals=tuple(signals),
        origin="simulation",
        coverage=tuple(
            Coverage(kind=kind, status="available", reason="collected") for kind in KINDS
        ),
    )
