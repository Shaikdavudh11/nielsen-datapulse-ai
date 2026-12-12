from fastapi.testclient import TestClient

from datapulse.core.config import Settings
from datapulse.main import create_app


def client() -> TestClient:
    app = create_app(Settings(environment="test", docs_enabled=True))
    return TestClient(app)


def test_platform_overview_exposes_implemented_capabilities_without_live_claims() -> None:
    response = client().get("/api/v1/platform/overview")
    assert response.status_code == 200
    payload = response.json()
    assert payload["source"] == "demo"
    assert "not connected to Nielsen private infrastructure" in payload["disclosure"]
    keys = {capability["key"] for capability in payload["capabilities"]}
    assert {
        "pipeline.health",
        "incident.investigation",
        "remediation.safety",
        "reporting.operations",
        "finops.costs",
        "failure.evaluation",
        "security.hardening",
        "automation.cicd",
    } <= keys
    assert payload["pipeline"]["status"] == "degraded"
    assert payload["incidents"]["open_count"] >= 1
    assert payload["reports"]["simulated_finops"] is True
    assert "not an actual AWS bill" in payload["reports"]["cost_summary"]
    assert payload["failure_evaluation"]["scenario_count"] == 15


def test_platform_overview_shows_successful_and_blocked_remediation_scenarios() -> None:
    payload = client().get("/api/v1/platform/overview").json()
    scenarios = {scenario["state"]: scenario for scenario in payload["remediation"]}
    assert scenarios["verified"]["recovery_verified"] is True
    assert len(scenarios["verified"]["checks"]) == 6
    assert scenarios["blocked"]["requires_approval"] is True
    assert scenarios["blocked"]["api_response_ok"] is False
    assert scenarios["verification_failed"]["api_response_ok"] is True
    assert scenarios["verification_failed"]["recovery_verified"] is False


def test_platform_reports_and_failure_evaluation_are_exported_as_api_resources() -> None:
    reports = client().get("/api/v1/platform/reports")
    assert reports.status_code == 200
    report_payload = reports.json()
    assert len(report_payload["reports"]) == 4
    assert any(report["kind"] == "cost_optimization" for report in report_payload["reports"])

    evaluation = client().get("/api/v1/platform/failure-evaluation")
    assert evaluation.status_code == 200
    evaluation_payload = evaluation.json()
    assert evaluation_payload["simulated"] is True
    assert len(evaluation_payload["scenarios"]) == 15
