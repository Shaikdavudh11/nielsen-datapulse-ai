"""Collect through owning modules and controlled adapters; never query foreign tables."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from datapulse.adapters.root_cause_kubernetes import read_history
from datapulse.adapters.root_cause_sources import read_logs, read_metrics
from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.modules.incidents.public import IncidentService, IncidentView, RelatedHistory
from datapulse.modules.telemetry.public import KINDS, Coverage, Signal, SignalBundle, job_evidence

# Rule -> observed component, evidence category, normalized code, measurement unit.
RULE_SIGNALS = {
    "consumer_lag": ("consumer", "kafka_status", "lag_high", "records"),
    "pipeline_freshness": ("consumer", "metric", "pipeline_stale", "seconds"),
    "etl_failure": ("etl", "etl_history", "etl_failed", "none"),
    "schema_drift": ("consumer", "metric", "schema_rejected", "count"),
    "duplicate_records": ("consumer", "metric", "duplicate_records", "records"),
    "missing_records": ("etl", "metric", "input_missing", "records"),
    "processing_throughput": ("consumer", "metric", "throughput_low", "records_per_second"),
    "dataset_completeness": ("dataset", "metric", "dataset_incomplete", "ratio"),
}


def saved_signals(history: RelatedHistory, now: datetime) -> list[Signal]:
    output = []
    for record in history.records:
        result, snapshot = record.result, record.snapshot
        if result.status != "breached":
            continue
        component, kind, code, unit = RULE_SIGNALS[result.rule]
        output.append(
            Signal.model_validate(
                dict(
                    kind=kind,
                    component=component,
                    code=code,
                    observed_at=snapshot.observed_at,
                    collected_at=now,
                    group=snapshot.group,
                    job_id=snapshot.job_id if component in {"etl", "dataset"} else None,
                    value=result.value,
                    threshold=result.threshold,
                    unit=unit,
                    reference="incident:" + str(record.id),
                )
            )
        )
    return output


def collect(database: Database, settings: Settings, incident: IncidentView) -> SignalBundle:
    policy, now = settings.root_cause, datetime.now(UTC)
    start = incident.opened_at - timedelta(seconds=policy.before_seconds)
    end = min(now, incident.opened_at + timedelta(seconds=policy.after_seconds))
    signals: list[Signal] = []
    coverage: dict[str, Coverage] = {
        kind: Coverage(kind=kind, status="disabled", reason="not_configured") for kind in KINDS
    }
    try:
        with database.transaction() as session:
            history = IncidentService(session).related(incident.id, start, end)
        signals.extend(saved_signals(history, datetime.now(UTC)))
        for kind in ("metric", "kafka_status", "etl_history"):
            coverage[kind] = Coverage.model_validate(
                dict(
                    kind=kind,
                    status="partial",
                    reason="truncated" if history.truncated else "partial_history",
                )
            )
    except Exception:
        for kind in ("metric", "kafka_status", "etl_history"):
            coverage[kind] = Coverage.model_validate(
                dict(kind=kind, status="unavailable", reason="not_available")
            )
    if incident.job_id is not None:
        try:
            job = job_evidence(database, incident.job_id)
            for attempt in job.history:
                code = {
                    "incomplete_input": "input_missing",
                    "duplicate_input": "duplicate_records",
                    "invalid_artifact": "invalid_artifact",
                    "digest_mismatch": "digest_mismatch",
                }.get(attempt.code or "", "etl_failed")
                if attempt.state not in {"completed", "failed"}:
                    continue
                signals.append(
                    Signal.model_validate(
                        dict(
                            kind="etl_history",
                            component="etl",
                            code="component_healthy" if attempt.state == "completed" else code,
                            observed_at=attempt.at,
                            collected_at=datetime.now(UTC),
                            group=incident.group,
                            job_id=incident.job_id,
                            reference="job:" + str(incident.job_id),
                        )
                    )
                )
            coverage["etl_history"] = Coverage(
                kind="etl_history", status="available", reason="collected"
            )
        except Exception:
            coverage["etl_history"] = Coverage(
                kind="etl_history", status="partial", reason="not_available"
            )
    else:
        coverage["etl_history"] = Coverage(
            kind="etl_history", status="unavailable", reason="no_job"
        )
    if policy.observability_enabled:
        readers: tuple[tuple[str, Callable[[], list[Signal]]], ...] = (
            ("metric", lambda: read_metrics(start, end, policy)),
            ("log", lambda: read_logs(start, end, incident.job_id, incident.group)),
        )
        for kind, reader in readers:
            try:
                signals.extend(reader())
                # Saved evaluations are sampled history, never a complete metric archive.
                coverage[kind] = Coverage.model_validate(
                    dict(
                        kind=kind,
                        status="partial" if kind == "metric" else "available",
                        reason="partial_history" if kind == "metric" else "collected",
                    )
                )
            except Exception:
                coverage[kind] = Coverage.model_validate(
                    dict(
                        kind=kind,
                        status="partial" if kind == "metric" else "unavailable",
                        reason="not_available",
                    )
                )
    if policy.kubernetes_enabled:
        try:
            signals.extend(read_history())
            for kind in ("kubernetes_event", "deployment"):
                # Kubernetes retains a limited event/revision history, not a full audit log.
                coverage[kind] = Coverage.model_validate(
                    dict(kind=kind, status="partial", reason="partial_history")
                )
        except Exception:
            for kind in ("kubernetes_event", "deployment"):
                coverage[kind] = Coverage.model_validate(
                    dict(kind=kind, status="unavailable", reason="not_available")
                )
    bounded = []
    for kind in KINDS:
        selected = sorted(
            {s.id: s for s in signals if s.kind == kind and start <= s.observed_at <= end}.values(),
            key=lambda s: (s.observed_at, s.id),
        )
        if len(selected) > 8:
            # Retain first seven and latest, explicitly disclose omitted middle records.
            selected = selected[:7] + selected[-1:]
            coverage[kind] = Coverage(kind=kind, status="partial", reason="truncated")
        bounded.extend(selected)
    return SignalBundle(signals=tuple(bounded), coverage=tuple(coverage[k] for k in KINDS))
