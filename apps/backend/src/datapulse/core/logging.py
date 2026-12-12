"""JSON application logs with a deliberately small, safe field set."""

import json
import logging
from datetime import UTC, datetime
from logging.config import dictConfig

from opentelemetry.trace import get_current_span


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        context = get_current_span().get_span_context()
        if context.is_valid:
            payload["trace_id"] = format(context.trace_id, "032x")
            payload["span_id"] = format(context.span_id, "016x")
        for field in (
            "request_id",
            "method",
            "route",
            "status_code",
            "duration_ms",
            "error_type",
            "trace_id",
            "span_id",
            "job_id",
            "state",
            "group",
        ):
            if hasattr(record, field):
                payload[field] = getattr(record, field)
        # Exception messages, traceback locals, headers, bodies and query strings are excluded.
        return json.dumps(payload, ensure_ascii=True)


def configure_logging(level: str) -> None:
    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {"json": {"()": JsonFormatter}},
            "handlers": {"json": {"class": "logging.StreamHandler", "formatter": "json"}},
            "loggers": {"datapulse": {"handlers": ["json"], "level": level, "propagate": False}},
        }
    )
