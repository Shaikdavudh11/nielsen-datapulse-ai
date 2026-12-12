"""Telemetry-owned read model; no other module reads telemetry persistence."""

import json
from datetime import timedelta
from hashlib import sha256
from typing import Protocol
from uuid import UUID

from sqlalchemy import exists, func, or_, select, tuple_
from sqlalchemy.orm import aliased

from datapulse.core.database import Database
from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.modules.telemetry.contracts import TOPIC
from datapulse.modules.telemetry.etl import DatasetRequest
from datapulse.modules.telemetry.evidence_models import DeliveryEvidence
from datapulse.modules.telemetry.job_models import ProcessingJob
from datapulse.modules.telemetry.models import ConsumerState, Receipt
from datapulse.modules.telemetry.reliability import ReliabilitySnapshot


class DatasetReader(Protocol):
    def get(self, key: str, max_bytes: int = 1024 * 1024) -> bytes: ...


def dataset_completeness(data: bytes, digest: str, request: DatasetRequest) -> float:
    """Integrity/shape mismatch is zero completeness; I/O unavailability is separate."""
    if sha256(data).hexdigest() != digest:
        return 0.0
    try:
        document = json.loads(data)
        if (
            document["job_id"] != str(request.job_id)
            or document["manifest"] != request.canonical_manifest()
            or document["synthetic"] is not True
            or any(
                type(document[k]) is not int or document[k] != 1
                for k in ("dataset_version", "transform_version", "enrichment_version")
            )
        ):
            return 0.0
        counts = document["completeness"]
        expected, actual, aggregated = (counts[k] for k in ("expected", "actual", "aggregated"))
        if any(type(v) is not int or v < 0 for v in (expected, actual, aggregated)):
            return 0.0
        if expected != len(request.events) or actual > expected or actual != aggregated:
            return 0.0
        rows = document["rows"]
        total = 0
        for row in rows:
            values = [row[k] for k in ("play", "pause", "complete", "total")]
            if any(type(v) is not int or v < 0 for v in values) or sum(values[:3]) != values[3]:
                return 0.0
            total += values[3]
        return actual / expected if total == aggregated else 0.0
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return 0.0


def collect_snapshot(
    database: Database,
    group: str,
    policy: ReliabilityPolicy,
    job_id: UUID | None = None,
    objects: DatasetReader | None = None,
) -> ReliabilitySnapshot:
    D = DeliveryEvidence
    previous = aliased(D)
    # All database measurements share one MVCC snapshot. Object I/O occurs afterward.
    with database.transaction() as session:
        session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        now = session.scalar(select(func.clock_timestamp()))
        assert now is not None
        start = now - timedelta(seconds=policy.window_seconds)
        window = (D.topic == TOPIC, D.observed_at > start, D.observed_at <= now)
        coverage = session.scalar(select(func.min(D.observed_at)).where(D.topic == TOPIC))
        drift = session.scalar(
            select(func.count()).select_from(D).where(*window, D.outcome == "schema_drift")
        )
        duplicates = session.scalar(
            select(func.count())
            .select_from(D)
            .where(
                *window,
                D.event_id.is_not(None),
                or_(
                    D.outcome == "event_conflict",
                    exists(
                        select(previous.id).where(
                            previous.topic == D.topic,
                            previous.source_id == D.source_id,
                            previous.event_id == D.event_id,
                            previous.id < D.id,
                        )
                    ),
                ),
            )
        )
        last = session.scalar(
            select(func.max(Receipt.stored_at)).where(
                Receipt.state == "stored",
                Receipt.stored_at <= now,
            )
        )
        count = session.scalar(
            select(func.count())
            .select_from(Receipt)
            .where(
                Receipt.state == "stored",
                Receipt.stored_at > start,
                Receipt.stored_at <= now,
            )
        )
        consumer = session.get(ConsumerState, group)
        job = session.get(ProcessingJob, job_id) if job_id else None
        if job_id and job is None:
            raise KeyError("Unknown job")
        request = (
            DatasetRequest.model_validate({"job_id": job.id, "events": job.manifest})
            if job
            else None
        )
        missing = None
        if request and job and job.state in {"completed", "failed"}:
            present = session.scalar(
                select(func.count())
                .select_from(Receipt)
                .where(
                    tuple_(Receipt.source_id, Receipt.event_id).in_(
                        [e.identity() for e in request.events]
                    ),
                    Receipt.state == "stored",
                )
            )
            missing = len(request.events) - int(present or 0)
        snapshot = ReliabilitySnapshot(
            observed_at=now,
            group=group,
            job_id=job_id,
            coverage_start=coverage,
            heartbeat_at=consumer.heartbeat_at if consumer else None,
            consumer_running=bool(
                consumer and consumer.status == "running" and consumer.assigned_partitions > 0
            ),
            lag=consumer.lag
            if consumer and consumer.lag is not None and consumer.lag >= 0
            else None,
            last_processed_at=last,
            failed=job.state == "failed" if job else None,
            schema_drift=drift,
            duplicates=duplicates,
            missing=missing,
            stored_in_window=count,
        )
        output = (job.output_key, job.output_digest) if job and job.state == "completed" else None
    if output and request:
        key, digest = output
        completeness = None
        if not key or not digest:
            completeness = 0.0
        elif objects:
            try:
                data = objects.get(key)
            except Exception:
                # Unavailable evidence cannot resolve a previous completeness incident.
                pass
            else:
                completeness = dataset_completeness(data, digest, request)
        snapshot = snapshot.model_copy(update={"completeness": completeness})
    return snapshot
