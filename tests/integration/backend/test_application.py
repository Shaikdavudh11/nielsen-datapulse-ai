import json
from datetime import datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from datapulse.api.dependencies import get_application_state
from datapulse.core.config import Settings
from datapulse.main import create_app
from datapulse.modules.health.service import ApplicationState


def test_lifespan_health_contract_and_openapi() -> None:
    app = create_app(Settings(environment="test"))
    with TestClient(app) as client:
        for path in ("/health/live", "/health/ready", "/api/v1/health"):
            response = client.get(path)
            assert response.status_code == 200
            assert response.headers["cache-control"] == "no-store"
            assert response.headers["x-content-type-options"] == "nosniff"
            assert response.headers["referrer-policy"] == "no-referrer"
            assert response.headers["x-frame-options"] == "DENY"
            assert (
                response.headers["permissions-policy"]
                == "camera=(), microphone=(), geolocation=()"
            )
            assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
            UUID(response.headers["x-request-id"])
        body = client.get("/api/v1/health").json()
        assert body["scope"] == "application"
        assert body["checks"] == [{"name": "application", "status": "ok"}]
        assert body["environment"] == "test"
        assert datetime.fromisoformat(body["checked_at"]).tzinfo is not None
        schema = client.get("/openapi.json").json()
        assert {
            "/health/database",
            "/health/consumer",
            "/health/live",
            "/health/ready",
            "/api/v1/health",
            "/api/v1/platform/overview",
            "/api/v1/platform/pipelines",
            "/api/v1/platform/pipelines/simulate",
            "/api/v1/platform/investigations",
            "/api/v1/platform/investigate",
            "/api/v1/platform/remediation",
            "/api/v1/platform/remediation/simulate",
            "/api/v1/platform/reports",
            "/api/v1/platform/reports/detail",
            "/api/v1/platform/failure-evaluation",
            "/api/v1/platform/failure-evaluation/export",
            "/api/v1/platform/system",
            "/api/v1/platform/architecture",
        } <= set(schema["paths"])
        assert schema["paths"]["/api/v1/health"]["get"]["responses"]["422"]["content"][
            "application/json"
        ]["schema"]["$ref"].endswith("/ErrorResponse")
        assert client.get("/docs").status_code == 200
    assert not app.state.lifecycle.ready


def test_readiness_failure_does_not_change_liveness() -> None:
    app = create_app(Settings(environment="test"))
    app.dependency_overrides[get_application_state] = lambda: ApplicationState(ready=False)
    with TestClient(app) as client:
        assert client.get("/health/live").status_code == 200
        for path in ("/health/ready", "/api/v1/health"):
            response = client.get(path)
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "not_ready"


@pytest.mark.parametrize(
    ("method", "path", "status", "code"),
    [
        ("GET", "/missing", 404, "not_found"),
        ("POST", "/api/v1/health", 405, "method_not_allowed"),
        ("GET", "/api/v1/health?unexpected=secret-canary", 422, "validation_error"),
        ("GET", "/api/v1/health?secret-canary=value", 422, "validation_error"),
    ],
)
def test_consistent_safe_error_contract(method: str, path: str, status: int, code: str) -> None:
    with TestClient(create_app(Settings(environment="test"))) as client:
        response = client.request(method, path, headers={"Origin": "http://localhost:3000"})
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert response.headers["cache-control"] == "no-store"
    assert "secret-canary" not in response.text


def test_request_id_propagation_and_validation() -> None:
    with TestClient(create_app(Settings(environment="test"))) as client:
        request_id = str(uuid4())
        response = client.get("/api/v1/health", headers={"X-Request-ID": request_id})
        assert response.headers["x-request-id"] == request_id
        response = client.get("/api/v1/health", headers={"X-Request-ID": "secret-canary"})
        assert response.status_code == 422
        UUID(response.headers["x-request-id"])
        assert "secret-canary" not in response.text


def test_unexpected_failure_is_safe_correlated_and_has_cors(
    capsys: pytest.CaptureFixture[str],
) -> None:
    app = create_app(Settings(environment="test"))

    @app.get("/test-error")
    def fail() -> None:
        raise RuntimeError("secret-canary")

    with TestClient(app) as client:
        response = client.get(
            "/test-error?credential=secret-canary",
            headers={"Origin": "http://localhost:3000"},
        )
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "secret-canary" not in response.text
    logs = capsys.readouterr().err
    assert "secret-canary" not in logs
    events = [json.loads(line) for line in logs.splitlines()]
    completed = next(event for event in events if event["event"] == "request.completed")
    assert completed["status_code"] == 500
    assert completed["request_id"] == response.headers["x-request-id"]


def test_cors_preflight_and_unapproved_origin() -> None:
    with TestClient(create_app(Settings(environment="test"))) as client:
        response = client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "X-Request-ID",
            },
        )
        assert response.status_code == 200
        UUID(response.headers["x-request-id"])
        assert "access-control-allow-credentials" not in response.headers
        response = client.options(
            "/api/v1/health",
            headers={
                "Origin": "https://unapproved.example",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "cors_not_allowed"
        assert "access-control-allow-origin" not in response.headers
        response = client.get("/api/v1/health", headers={"Origin": "https://unapproved.example"})
        assert "access-control-allow-origin" not in response.headers


def test_production_documentation_is_disabled() -> None:
    app = create_app(Settings(environment="production", cors_origins=["https://app.example.com"]))
    with TestClient(app) as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path).status_code == 404


def test_docs_and_redoc_allow_swagger_assets_while_api_keeps_strict_csp() -> None:
    app = create_app(Settings(environment="test"))
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert (
            health.headers["content-security-policy"]
            == "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        )
        for path in ("/docs", "/redoc"):
            response = client.get(path)
            assert response.status_code == 200
            csp = response.headers["content-security-policy"]
            assert "https://cdn.jsdelivr.net" in csp
            assert "connect-src 'self'" in csp
            assert "frame-ancestors 'none'" in csp
