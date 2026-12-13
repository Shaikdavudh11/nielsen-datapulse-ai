"""Live telemetry time-series, bounded SSE streaming, and trace correlation endpoints."""

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import AwareDatetime

from datapulse.api.v1.platform_common import StrictModel
from datapulse.core.reliability_config import ReliabilityPolicy

router = APIRouter(prefix="/platform/telemetry", tags=["platform-telemetry"])


class TelemetryPoint(StrictModel):
    timestamp: AwareDatetime
    consumer_lag: int
    lag_threshold: int
    throughput_per_sec: float
    freshness_seconds: float
    freshness_threshold: float
    completeness: float
    trace_id: str
    span_id: str


class TraceLogEntry(StrictModel):
    timestamp: AwareDatetime
    trace_id: str
    span_id: str
    request_id: str
    component: Literal["api", "kafka_consumer", "etl_worker", "reliability_engine"]
    event: str
    level: Literal["INFO", "WARNING", "ERROR"]
    duration_ms: float


class TelemetrySeriesResponse(StrictModel):
    generated_at: AwareDatetime
    source: Literal["observed", "simulation"]
    disclosure: str
    points: tuple[TelemetryPoint, ...]
    traces: tuple[TraceLogEntry, ...]


def _trace_pair(seed: str) -> tuple[str, str]:
    digest = sha256(seed.encode()).hexdigest()
    return digest[:32], digest[32:48]


def _make_point(
    now: datetime,
    step: int,
    policy: ReliabilityPolicy,
    observed_lag: int | None = None,
) -> tuple[TelemetryPoint, TraceLogEntry]:
    lag_wave = (140, 220, 410, 780, 1180, 1340, 1120, 860, 520, 310, 240, 190)
    lag = (
        observed_lag
        if observed_lag is not None
        else lag_wave[step % len(lag_wave)]
    )
    throughput = round(max(0.05, 4.2 - (lag / 500.0)), 2)
    freshness = round(18.0 + (lag / 4.2), 1)
    completeness = 0.91 if lag > policy.max_lag else 1.0
    trace_id, span_id = _trace_pair(f"datapulse:telemetry:{now.isoformat()}:{step}")

    point = TelemetryPoint(
        timestamp=now,
        consumer_lag=lag,
        lag_threshold=policy.max_lag,
        throughput_per_sec=throughput,
        freshness_seconds=freshness,
        freshness_threshold=policy.max_freshness_seconds,
        completeness=completeness,
        trace_id=trace_id,
        span_id=span_id,
    )
    level: Literal["INFO", "WARNING", "ERROR"] = (
        "WARNING" if lag > policy.max_lag else "INFO"
    )
    component: Literal["api", "kafka_consumer", "etl_worker", "reliability_engine"] = (
        "kafka_consumer"
        if step % 3 == 0
        else ("etl_worker" if step % 3 == 1 else "reliability_engine")
    )
    event = (
        "consumer.lag_threshold_exceeded"
        if lag > policy.max_lag
        else (
            "etl.dataset_published"
            if component == "etl_worker"
            else "telemetry.window_evaluated"
        )
    )
    trace = TraceLogEntry(
        timestamp=now,
        trace_id=trace_id,
        span_id=span_id,
        request_id=str(uuid4()),
        component=component,
        event=event,
        level=level,
        duration_ms=round(12.5 + (step % 7) * 4.3, 2),
    )
    return point, trace


def _observed_lag(request: Request) -> int | None:
    consumer_query = getattr(request.app.state, "consumer_health", None)
    if consumer_query is None:
        return None
    try:
        health = consumer_query()
        if health.status == "ok" and health.lag is not None:
            return int(health.lag)
    except Exception:
        return None
    return None


@router.get(
    "/series",
    response_model=TelemetrySeriesResponse,
    operation_id="get_platform_telemetry_series",
)
async def get_platform_telemetry_series(
    request: Request, response: Response
) -> TelemetrySeriesResponse:
    response.headers["Cache-Control"] = "no-store"
    now = datetime.now(UTC)
    policy = ReliabilityPolicy()
    live_lag = _observed_lag(request)
    points: list[TelemetryPoint] = []
    traces: list[TraceLogEntry] = []
    total = 12
    for idx in range(total):
        ts = now - timedelta(seconds=(total - 1 - idx) * 15)
        lag_override = live_lag if (idx == total - 1 and live_lag is not None) else None
        point, trace = _make_point(ts, idx, policy, observed_lag=lag_override)
        points.append(point)
        traces.append(trace)
    source: Literal["observed", "simulation"] = (
        "observed" if live_lag is not None else "simulation"
    )
    return TelemetrySeriesResponse(
        generated_at=now,
        source=source,
        disclosure=(
            "Live consumer lag integrated from local consumer probe."
            if source == "observed"
            else "Deterministic simulated telemetry stream; connect PostgreSQL + Redpanda for "
            "live consumer metrics."
        ),
        points=tuple(points),
        traces=tuple(reversed(traces)),
    )


@router.get(
    "/stream",
    operation_id="stream_platform_telemetry",
)
async def stream_platform_telemetry(
    request: Request,
    count: Annotated[int, Query(ge=1, le=30)] = 12,
    interval_ms: Annotated[int, Query(ge=50, le=5000)] = 1000,
) -> StreamingResponse:
    policy = ReliabilityPolicy()

    async def event_generator() -> AsyncIterator[str]:
        for step in range(count):
            if await request.is_disconnected():
                break
            now = datetime.now(UTC)
            live_lag = _observed_lag(request)
            point, trace = _make_point(now, step + 12, policy, observed_lag=live_lag)
            payload = json.dumps(
                {
                    "source": "observed" if live_lag is not None else "simulation",
                    "point": point.model_dump(mode="json"),
                    "trace": trace.model_dump(mode="json"),
                },
                separators=(",", ":"),
            )
            yield f"event: telemetry\ndata: {payload}\n\n"
            if step < count - 1:
                await asyncio.sleep(interval_ms / 1000)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
