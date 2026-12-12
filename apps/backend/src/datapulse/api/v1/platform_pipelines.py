"""Synthetic streaming, deterministic ETL, and reliability simulation endpoints."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import AwareDatetime, Field

from datapulse.api.v1.platform_common import DEMO_GROUP, DEMO_JOB_ID, StrictModel, build_snapshot
from datapulse.core.reliability_config import ReliabilityPolicy
from datapulse.modules.simulation.public import generate_events
from datapulse.modules.telemetry.public import (
    DLQ_TOPIC,
    TOPIC,
    AudienceEvent,
    DatasetRequest,
    EventRef,
    InputInvalid,
    ProcessedEvent,
    ReliabilitySnapshot,
    RuleResult,
    dataset_key,
    evaluate,
    transform,
)

router = APIRouter(prefix="/platform/pipelines", tags=["platform-pipelines"])

PipelinePreset = Literal[
    "healthy",
    "degraded_baseline",
    "all_eight_failures",
    "consumer_lag",
    "schema_drift",
    "incomplete_dataset",
    "etl_failure",
]


class StreamConfigView(StrictModel):
    topic: str
    dlq_topic: str
    consumer_group: str
    schema_version: int
    retry_attempts: int
    etl_states: tuple[str, ...]


class EtlDatasetRow(StrictModel):
    source_id: str
    content_id: str
    event_date: str
    media_format: Literal["video", "audio"]
    play: int
    pause: int
    complete: int
    total: int


class EtlRunPreview(StrictModel):
    job_id: UUID
    state: Literal["completed", "failed"]
    error_code: str | None = None
    expected_events: int
    actual_events: int
    output_key: str | None = None
    dataset_digest: str | None = None
    rows: tuple[EtlDatasetRow, ...] = ()
    history: tuple[str, ...] = ()


class PipelineSimulationRequest(StrictModel):
    preset: PipelinePreset = "degraded_baseline"
    batch_size: int = Field(default=6, ge=2, le=20, strict=True)
    seed: int = Field(default=42, ge=1, le=999999, strict=True)
    inject_duplicate: bool = False
    inject_schema_drift: bool = False
    drop_last_for_etl: bool = False


class PipelineSimulationResponse(StrictModel):
    generated_at: AwareDatetime
    source: Literal["simulation"] = "simulation"
    preset: PipelinePreset
    stream_config: StreamConfigView
    policy: ReliabilityPolicy
    events: tuple[AudienceEvent, ...]
    processed_count: int
    duplicate_skipped_count: int
    dlq_rejected_count: int
    dlq_reasons: tuple[str, ...]
    etl: EtlRunPreview
    snapshot: ReliabilitySnapshot
    rule_results: tuple[RuleResult, ...]
    open_incident_rules: tuple[str, ...]


class RuntimeDependencyStatus(StrictModel):
    database_configured: bool
    database_ready: bool
    consumer_configured: bool
    consumer_status: str


class PipelinesWorkspaceResponse(StrictModel):
    generated_at: AwareDatetime
    source: Literal["demo"] = "demo"
    runtime: RuntimeDependencyStatus
    baseline: PipelineSimulationResponse


def _runtime_status(request: Request) -> RuntimeDependencyStatus:
    database = getattr(request.app.state, "database", None)
    db_ready = False
    if database is not None:
        try:
            database.check()
            db_ready = True
        except Exception:
            db_ready = False
    consumer_query = getattr(request.app.state, "consumer_health", None)
    consumer_status = "not_configured"
    if consumer_query is not None:
        try:
            health = consumer_query()
            consumer_status = str(health.status)
        except Exception:
            consumer_status = "unavailable"
    return RuntimeDependencyStatus(
        database_configured=database is not None,
        database_ready=db_ready,
        consumer_configured=consumer_query is not None,
        consumer_status=consumer_status,
    )


def _snapshot_for_preset(
    preset: PipelinePreset,
    now: datetime,
    *,
    etl_failed: bool,
    schema_drift_count: int,
    duplicate_count: int,
    missing_count: int,
    stored_count: int,
    completeness_ratio: float,
) -> ReliabilitySnapshot:
    if preset == "healthy":
        return ReliabilitySnapshot(
            observed_at=now,
            group=DEMO_GROUP,
            job_id=DEMO_JOB_ID,
            coverage_start=now - timedelta(minutes=10),
            heartbeat_at=now - timedelta(seconds=5),
            consumer_running=True,
            lag=0,
            last_processed_at=now - timedelta(seconds=10),
            failed=etl_failed,
            schema_drift=schema_drift_count,
            duplicates=duplicate_count,
            missing=missing_count,
            stored_in_window=stored_count,
            completeness=completeness_ratio,
        )
    if preset == "all_eight_failures":
        return ReliabilitySnapshot(
            observed_at=now,
            group=DEMO_GROUP,
            job_id=DEMO_JOB_ID,
            coverage_start=now - timedelta(minutes=10),
            heartbeat_at=now - timedelta(seconds=5),
            consumer_running=True,
            lag=1850,
            last_processed_at=now - timedelta(seconds=620),
            failed=True,
            schema_drift=max(1, schema_drift_count),
            duplicates=max(3, duplicate_count),
            missing=max(5, missing_count),
            stored_in_window=1,
            completeness=min(0.65, completeness_ratio),
        )
    if preset == "consumer_lag":
        return ReliabilitySnapshot(
            observed_at=now,
            group=DEMO_GROUP,
            job_id=DEMO_JOB_ID,
            coverage_start=now - timedelta(minutes=10),
            heartbeat_at=now - timedelta(seconds=8),
            consumer_running=True,
            lag=2450,
            last_processed_at=now - timedelta(seconds=450),
            failed=etl_failed,
            schema_drift=schema_drift_count,
            duplicates=duplicate_count,
            missing=missing_count,
            stored_in_window=stored_count,
            completeness=completeness_ratio,
        )
    if preset == "schema_drift":
        return ReliabilitySnapshot(
            observed_at=now,
            group=DEMO_GROUP,
            job_id=DEMO_JOB_ID,
            coverage_start=now - timedelta(minutes=10),
            heartbeat_at=now - timedelta(seconds=8),
            consumer_running=True,
            lag=120,
            last_processed_at=now - timedelta(seconds=45),
            failed=etl_failed,
            schema_drift=max(2, schema_drift_count),
            duplicates=duplicate_count,
            missing=missing_count,
            stored_in_window=stored_count,
            completeness=completeness_ratio,
        )
    if preset == "incomplete_dataset":
        return ReliabilitySnapshot(
            observed_at=now,
            group=DEMO_GROUP,
            job_id=DEMO_JOB_ID,
            coverage_start=now - timedelta(minutes=10),
            heartbeat_at=now - timedelta(seconds=8),
            consumer_running=True,
            lag=40,
            last_processed_at=now - timedelta(seconds=30),
            failed=True,
            schema_drift=schema_drift_count,
            duplicates=duplicate_count,
            missing=max(2, missing_count),
            stored_in_window=stored_count,
            completeness=min(0.75, completeness_ratio),
        )
    if preset == "etl_failure":
        return ReliabilitySnapshot(
            observed_at=now,
            group=DEMO_GROUP,
            job_id=DEMO_JOB_ID,
            coverage_start=now - timedelta(minutes=10),
            heartbeat_at=now - timedelta(seconds=12),
            consumer_running=True,
            lag=340,
            last_processed_at=now - timedelta(seconds=90),
            failed=True,
            schema_drift=schema_drift_count,
            duplicates=duplicate_count,
            missing=missing_count,
            stored_in_window=stored_count,
            completeness=completeness_ratio,
        )
    return build_snapshot(now)


def _run_simulation(
    request: PipelineSimulationRequest, now: datetime
) -> PipelineSimulationResponse:
    policy = ReliabilityPolicy()
    start = now - timedelta(minutes=5)
    events = tuple(generate_events(request.batch_size, request.seed, start))
    inject_duplicate = request.inject_duplicate or request.preset == "all_eight_failures"
    inject_drift = request.inject_schema_drift or request.preset in {
        "schema_drift",
        "all_eight_failures",
    }
    drop_last = request.drop_last_for_etl or request.preset in {
        "incomplete_dataset",
        "etl_failure",
        "all_eight_failures",
    }

    duplicate_skipped = 1 if inject_duplicate else 0
    dlq_reasons: list[str] = []
    if inject_drift:
        dlq_reasons.append("invalid_message: schema_version=2 rejected to DLQ")

    processed = [
        ProcessedEvent(
            **event.model_dump(),
            processing_timestamp=event.event_timestamp + timedelta(seconds=2),
        )
        for event in events
    ]
    manifest_refs = [
        EventRef(source_id=event.source_id, event_id=event.event_id) for event in events
    ]
    etl_input = processed[:-1] if drop_last else processed
    dataset_request = DatasetRequest(job_id=DEMO_JOB_ID, events=manifest_refs)

    etl_preview: EtlRunPreview
    try:
        payload = transform(dataset_request, etl_input)
        key, digest = dataset_key(DEMO_JOB_ID, payload)
        doc: dict[str, Any] = json.loads(payload)
        rows = tuple(EtlDatasetRow.model_validate(row) for row in doc["rows"])
        etl_preview = EtlRunPreview(
            job_id=DEMO_JOB_ID,
            state="completed",
            expected_events=len(manifest_refs),
            actual_events=len(etl_input),
            output_key=key,
            dataset_digest=digest,
            rows=rows,
            history=("Pending", "Running", "Completed"),
        )
        etl_failed = False
    except InputInvalid as error:
        etl_preview = EtlRunPreview(
            job_id=DEMO_JOB_ID,
            state="failed",
            error_code=error.code,
            expected_events=len(manifest_refs),
            actual_events=len(etl_input),
            history=(
                "Pending",
                "Running",
                "Retrying (attempt 2)",
                "Retrying (attempt 3)",
                "Failed",
            ),
        )
        etl_failed = True

    missing_count = max(0, len(manifest_refs) - len(etl_input))
    completeness_ratio = round(len(etl_input) / len(manifest_refs), 3)
    snapshot = _snapshot_for_preset(
        request.preset,
        now,
        etl_failed=etl_failed,
        schema_drift_count=len(dlq_reasons),
        duplicate_count=duplicate_skipped,
        missing_count=missing_count,
        stored_count=len(etl_input),
        completeness_ratio=completeness_ratio,
    )
    rule_results = tuple(evaluate(snapshot, policy))
    open_rules = tuple(r.rule for r in rule_results if r.status == "breached")
    return PipelineSimulationResponse(
        generated_at=now,
        preset=request.preset,
        stream_config=StreamConfigView(
            topic=TOPIC,
            dlq_topic=DLQ_TOPIC,
            consumer_group=DEMO_GROUP,
            schema_version=1,
            retry_attempts=3,
            etl_states=("Pending", "Running", "Completed", "Failed", "Retrying"),
        ),
        policy=policy,
        events=events,
        processed_count=len(processed),
        duplicate_skipped_count=duplicate_skipped,
        dlq_rejected_count=len(dlq_reasons),
        dlq_reasons=tuple(dlq_reasons),
        etl=etl_preview,
        snapshot=snapshot,
        rule_results=rule_results,
        open_incident_rules=open_rules,
    )


@router.get(
    "",
    response_model=PipelinesWorkspaceResponse,
    operation_id="get_platform_pipelines",
)
async def get_platform_pipelines(
    request: Request, response: Response
) -> PipelinesWorkspaceResponse:
    response.headers["Cache-Control"] = "no-store"
    now = datetime.now(UTC)
    baseline = _run_simulation(PipelineSimulationRequest(preset="degraded_baseline"), now)
    return PipelinesWorkspaceResponse(
        generated_at=now,
        runtime=_runtime_status(request),
        baseline=baseline,
    )


@router.post(
    "/simulate",
    response_model=PipelineSimulationResponse,
    operation_id="simulate_platform_pipeline",
)
async def simulate_platform_pipeline(
    payload: PipelineSimulationRequest, response: Response
) -> PipelineSimulationResponse:
    response.headers["Cache-Control"] = "no-store"
    return _run_simulation(payload, datetime.now(UTC))
