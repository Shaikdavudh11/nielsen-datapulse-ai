"""Fixed local read-only monitoring queries and redacted observation projection."""

import http.client
import json
import math
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

from datapulse.core.root_cause_config import RootCausePolicy
from datapulse.modules.telemetry.public import Signal

WORKLOADS = {"consumer": "consumer", "redpanda": "kafka"}
SELECTOR = '{namespace="datapulse",container=~"consumer|redpanda"}'
CPU_QUERY = f"rate(container_cpu_usage_seconds_total{SELECTOR}[1m])"
MEMORY_QUERY = (
    f"(container_memory_working_set_bytes{SELECTOR} / container_spec_memory_limit_bytes{SELECTOR})"
)
LOG_QUERY = '{service_name="datapulse-backend"}'


def local_query(service: str, parameters: dict[str, str]) -> dict[str, Any]:
    # No caller-supplied host/path, proxy, redirect, retry, or arbitrary query tool.
    endpoints = {
        "prometheus": (9090, "/api/v1/query_range"),
        "loki": (3100, "/loki/api/v1/query_range"),
    }
    port, path = endpoints[service]
    connection = http.client.HTTPConnection(service, port, timeout=4)
    try:
        connection.request("GET", path + "?" + urlencode(parameters))
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("Monitoring source unavailable")
        raw = response.read(262145)
        if len(raw) > 262144:
            raise ValueError("Monitoring response exceeds budget")
        result: dict[str, Any] = json.loads(raw)
        if result.get("status") != "success":
            raise ValueError("Monitoring source failed")
        return result
    finally:
        connection.close()


def reference(source: str, identity: str) -> str:
    return source + ":" + sha256(identity.encode()).hexdigest()


def metrics(
    document: dict[str, Any], code: str, threshold: float, collected: datetime
) -> list[Signal]:
    data = document["data"]
    if data["resultType"] != "matrix" or len(data["result"]) > 20:
        raise ValueError("Unsupported metric scope")
    output = []
    for series in data["result"]:
        labels = series["metric"]
        component = WORKLOADS.get(labels.get("container"))
        if labels.get("namespace") != "datapulse" or component is None:
            continue
        if len(series["values"]) > 281:
            raise ValueError("Metric series exceeds window budget")
        # Keep the peak breach per series with its original observation time.
        samples = [(float(v), float(t)) for t, v in series["values"]]
        finite = [(v, t) for v, t in samples if math.isfinite(v) and math.isfinite(t)]
        if not finite:
            continue
        value, at = max(finite)
        if value <= threshold:
            continue
        output.append(
            Signal.model_validate(
                dict(
                    kind="metric",
                    component=component,
                    code=code,
                    observed_at=datetime.fromtimestamp(at, UTC),
                    collected_at=collected,
                    value=value,
                    threshold=threshold,
                    unit="cores" if code == "cpu_high" else "ratio",
                    reference=reference("prometheus", json.dumps(labels, sort_keys=True)),
                )
            )
        )
    return output


def logs(
    document: dict[str, Any], job_id: UUID | None, group: str, collected: datetime
) -> list[Signal]:
    data = document["data"]
    if data["resultType"] != "streams":
        raise ValueError("Unsupported log response")
    entries = [(stream["stream"], entry) for stream in data["result"] for entry in stream["values"]]
    if len(entries) >= 50:
        raise ValueError("Log query may be truncated")
    output = []
    for labels, (timestamp, body) in entries:
        if labels.get("service_name") != "datapulse-backend":
            continue
        try:
            record = json.loads(body)
        except (ValueError, TypeError):
            continue
        event = record.get("event")
        component, code, scoped_job = "consumer", "consumer_failed", None
        if event == "consumer.failed":
            # Do not attribute a different consumer group's failure to this incident.
            if record.get("group") != group:
                continue
        elif event == "etl.finished":
            if job_id is None or record.get("job_id") != str(job_id):
                continue
            component, scoped_job = "etl", job_id
            state = record.get("state")
            if state not in {"failed", "completed"}:
                continue
            code = "etl_failed" if state == "failed" else "component_healthy"
        else:
            continue
        output.append(
            Signal.model_validate(
                dict(
                    kind="log",
                    component=component,
                    code=code,
                    group=group,
                    job_id=scoped_job,
                    observed_at=datetime.fromtimestamp(int(timestamp) / 1e9, UTC),
                    collected_at=collected,
                    reference=reference("loki", timestamp + body),
                )
            )
        )
    return output


def read_metrics(start: datetime, end: datetime, policy: RootCausePolicy) -> list[Signal]:
    output = []
    for query, code, threshold in (
        (CPU_QUERY, "cpu_high", policy.cpu_cores_threshold),
        (MEMORY_QUERY, "memory_high", policy.memory_ratio_threshold),
    ):
        document = local_query(
            "prometheus",
            dict(query=query, start=str(start.timestamp()), end=str(end.timestamp()), step="15"),
        )
        output.extend(metrics(document, code, threshold, datetime.now(UTC)))
    return output


def read_logs(start: datetime, end: datetime, job_id: UUID | None, group: str) -> list[Signal]:
    document = local_query(
        "loki",
        dict(
            query=LOG_QUERY,
            start=str(int(start.timestamp() * 1e9)),
            end=str(int(end.timestamp() * 1e9)),
            limit="50",
            direction="forward",
        ),
    )
    return logs(document, job_id, group, datetime.now(UTC))
