import json
import logging
from unittest.mock import Mock

from fastapi.testclient import TestClient
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
from prometheus_client import CollectorRegistry, generate_latest

from datapulse.core.config import Settings
from datapulse.core.observability import DomainCollector, SafeOTelHandler
from datapulse.main import create_app


def test_metrics_are_opt_in():
    with TestClient(create_app(Settings(environment="test"))) as client:
        assert client.get("/metrics").status_code == 404


def test_metrics_bound_labels_and_record_errors(capsys):
    app = create_app(Settings(environment="test", metrics_enabled=True))

    @app.get("/test-error")
    def fail():
        raise RuntimeError("secret-canary")

    with TestClient(app) as client:
        baseline = client.get("/metrics").text
        assert 'route="/test-error",status="500"} 0.0' in baseline
        assert 'route="/health/consumer",status="503"} 0.0' in baseline
        for i in range(4):
            client.get(f"/unknown-{i}?secret=secret-canary")
        client.get("/test-error")
        client.get("/health/live")
        data = client.get("/metrics").text
        assert 'route="unmatched",status="404"} 4.0' in data
        assert 'route="/test-error",status="500"} 1.0' in data
        assert "datapulse_domain_collection_up 0.0" in data
        assert "unknown-" not in data and "secret-canary" not in data
        assert 'route="/metrics"' not in data
    records = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    requests = [
        r for r in records if r["event"] == "request.completed" and r["route"] != "/metrics"
    ]
    spans = [r for r in records if r["event"] == "trace.completed"]
    assert requests and spans
    assert {r["trace_id"] for r in requests} == {r["trace_id"] for r in spans}
    assert "secret-canary" not in json.dumps(records)


def test_failed_collection_omits_domain_values():
    registry = CollectorRegistry()
    registry.register(DomainCollector(Mock(side_effect=RuntimeError("secret-canary"))))
    data = generate_latest(registry).decode()
    assert "datapulse_domain_collection_up 0.0" in data
    assert "consumer_healthy" not in data and "secret-canary" not in data


def test_otel_export_uses_allowlisted_json():
    provider = LoggerProvider(shutdown_on_exit=False)
    exporter = InMemoryLogRecordExporter()
    provider.add_log_record_processor(SimpleLogRecordProcessor(exporter))
    handler = SafeOTelHandler(provider)
    record = logging.LogRecord("datapulse", logging.ERROR, "", 0, "request.failed", (), None)
    record.token = "secret-canary"
    record.request_id = "test-id"
    handler.emit(record)
    body = exporter.get_finished_logs()[0].log_record.body
    assert json.loads(body)["request_id"] == "test-id"
    assert "secret-canary" not in body
    provider.shutdown()
