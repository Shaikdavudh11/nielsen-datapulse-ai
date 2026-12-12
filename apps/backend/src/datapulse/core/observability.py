"""Bounded metrics and allowlisted OpenTelemetry export; no domain dependencies."""

import logging
from collections.abc import Callable, Iterable, Sequence
from contextlib import suppress
from typing import Any

from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.logs import SeverityNumber
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from prometheus_client import CollectorRegistry, Counter, Histogram
from prometheus_client.core import (
    CounterMetricFamily,
    GaugeMetricFamily,
    HistogramMetricFamily,
    Metric,
)

from datapulse.core.logging import JsonFormatter

DURATION_BUCKETS = (0.01, 0.1, 1.0, 5.0, 15.0, 60.0, 120.0)


class SafeOTelHandler(logging.Handler):
    def __init__(self, provider: LoggerProvider) -> None:
        super().__init__()
        self.otel_logger = provider.get_logger("datapulse")
        self.setFormatter(JsonFormatter())

    def emit(self, record: logging.LogRecord) -> None:
        # Export failure must never break application execution.
        with suppress(Exception):
            self.otel_logger.emit(
                body=self.format(record),
                severity_number=(
                    SeverityNumber.ERROR if record.levelno >= 40 else SeverityNumber.INFO
                ),
                severity_text=record.levelname,
            )


class SpanLogExporter(SpanExporter):
    """Export summaries into correlated logs; no trace-store dependency is claimed."""

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        for span in spans:
            if span.context is None:
                continue
            logging.getLogger("datapulse.tracing").info(
                "trace.completed",
                extra={
                    "route": span.name,
                    "trace_id": format(span.context.trace_id, "032x"),
                    "span_id": format(span.context.span_id, "016x"),
                    "duration_ms": ((span.end_time or 0) - (span.start_time or 0)) / 1e6,
                },
            )
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        pass


class DomainCollector:
    def __init__(self, snapshot: Callable[[], dict[str, Any]]) -> None:
        self.snapshot = snapshot

    def describe(self) -> Iterable[Metric]:
        return []

    def collect(self) -> Iterable[Metric]:
        up = GaugeMetricFamily(
            "datapulse_domain_collection_up", "Domain database collection availability"
        )
        try:
            values = self.snapshot()
        except Exception:
            up.add_metric([], 0)
            yield up
            return
        up.add_metric([], 1)
        yield up
        for name, help_text in (
            ("collected_at_seconds", "Last successful domain collection Unix timestamp"),
            ("consumer_healthy", "Fresh assigned consumer heartbeat: 1 healthy, 0 otherwise"),
            ("consumer_heartbeat_seconds", "Last consumer heartbeat Unix timestamp"),
            ("consumer_lag", "Committed offset lag, absent when stale or unknown"),
        ):
            if name in values:
                metric = GaugeMetricFamily("datapulse_" + name, help_text)
                metric.add_metric([], values[name])
                yield metric
        for name in ("events_stored", "jobs_failed", "consumer_processed", "consumer_rejected"):
            counter = CounterMetricFamily("datapulse_" + name, name.replace("_", " "))
            counter.add_metric([], values[name])
            yield counter
        states = GaugeMetricFamily("datapulse_jobs", "Durable jobs by state", labels=["state"])
        for state, count in values["states"].items():
            states.add_metric([state], count)
        yield states
        duration = HistogramMetricFamily(
            "datapulse_etl_duration_seconds", "Final completed ETL attempt duration"
        )
        duration.add_metric([], values["duration_buckets"], values["duration_sum"])
        yield duration


class Observability:
    def __init__(self, endpoint: str | None = None) -> None:
        self.registry = CollectorRegistry()
        self.requests = Counter(
            "datapulse_http_requests",
            "HTTP requests",
            ["route", "method", "status"],
            registry=self.registry,
        )
        self.duration = Histogram(
            "datapulse_http_duration_seconds",
            "HTTP request duration",
            ["route", "method"],
            buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
            registry=self.registry,
        )
        resource = Resource.create({"service.name": "datapulse-backend"})
        self.traces = TracerProvider(resource=resource, shutdown_on_exit=False)
        self.traces.add_span_processor(SimpleSpanProcessor(SpanLogExporter()))
        self.tracer = self.traces.get_tracer("datapulse")
        self.logs: LoggerProvider | None = None
        self.handler: SafeOTelHandler | None = None
        if endpoint:
            self.logs = LoggerProvider(resource=resource, shutdown_on_exit=False)
            self.logs.add_log_record_processor(
                BatchLogRecordProcessor(
                    OTLPLogExporter(endpoint=endpoint, timeout=2),
                    max_queue_size=512,
                    max_export_batch_size=64,
                    schedule_delay_millis=1000,
                    export_timeout_millis=2000,
                )
            )
            self.handler = SafeOTelHandler(self.logs)
            logging.getLogger("datapulse").addHandler(self.handler)

    def close(self) -> None:
        self.traces.shutdown()
        if self.handler:
            logging.getLogger("datapulse").removeHandler(self.handler)
        if self.logs:
            self.logs.shutdown()
