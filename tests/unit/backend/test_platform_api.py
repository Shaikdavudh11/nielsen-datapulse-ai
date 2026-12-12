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
        "failure.evaluation",
        "security.hardening",
        "system.probes",
    } <= keys
    assert payload["pipeline"]["status"] == "degraded"
    assert payload["incidents"]["open_count"] >= 1
    assert payload["reports"]["report_count"] == 8
    assert payload["reports"]["simulated_finops"] is True
    assert "not an actual AWS bill" in payload["reports"]["cost_summary"]
    assert payload["failure_evaluation"]["scenario_count"] == 15


def test_platform_pipelines_and_simulation_presets() -> None:
    api = client()
    workspace = api.get("/api/v1/platform/pipelines")
    assert workspace.status_code == 200
    baseline = workspace.json()["baseline"]
    assert baseline["stream_config"]["topic"] == "datapulse.audience.v1"
    assert len(baseline["rule_results"]) == 8

    healthy = api.post(
        "/api/v1/platform/pipelines/simulate",
        json={"preset": "healthy", "batch_size": 4, "seed": 7},
    )
    assert healthy.status_code == 200
    healthy_payload = healthy.json()
    assert healthy_payload["etl"]["state"] == "completed"
    assert healthy_payload["etl"]["output_key"].startswith("processed/datasets/")
    assert healthy_payload["open_incident_rules"] == []

    all_eight = api.post(
        "/api/v1/platform/pipelines/simulate",
        json={"preset": "all_eight_failures", "batch_size": 4, "seed": 7},
    )
    assert all_eight.status_code == 200
    all_eight_payload = all_eight.json()
    assert all_eight_payload["etl"]["state"] == "failed"
    assert all_eight_payload["etl"]["error_code"] == "incomplete_input"
    assert all_eight_payload["dlq_rejected_count"] == 1
    assert len(all_eight_payload["open_incident_rules"]) == 8


def test_platform_investigations_and_grounded_orchestrator() -> None:
    api = client()
    workspace = api.get("/api/v1/platform/investigations")
    assert workspace.status_code == 200
    payload = workspace.json()
    assert len(payload["graph"]["nodes"]) == 6
    assert len(payload["tools"]) == 4
    scenario_keys = {item["key"] for item in payload["scenarios"]}
    assert scenario_keys == {
        "consumer-oom",
        "consumer-image-pull",
        "broker-scheduling",
        "platform-demo",
    }

    answer = api.post(
        "/api/v1/platform/investigate",
        json={
            "scenario": "consumer-oom",
            "question": "Why did the ETL job fail and are Kubernetes pods restarting?",
        },
    )
    assert answer.status_code == 200
    report = answer.json()["report"]
    assert report["mode"] == "offline"
    assert "kubernetes" in report["tool_trace"]
    assert "etl" in report["tool_trace"]
    assert len(report["findings"]) >= 3
    assert len(report["evidence"]) >= 3


def test_platform_remediation_policies_and_simulator() -> None:
    api = client()
    workspace = api.get("/api/v1/platform/remediation")
    assert workspace.status_code == 200
    data = workspace.json()
    assert len(data["policies"]) == 5
    assert len(data["scenarios"]) == 5
    assert all(
        len(s["checks"]) == 6 for s in data["scenarios"] if s["state"] != "blocked"
    )

    blocked = api.post(
        "/api/v1/platform/remediation/simulate",
        json={"action": "restart_workload", "target": "consumer", "approved": False},
    )
    assert blocked.status_code == 200
    assert blocked.json()["outcome"] == "blocked_needs_approval"

    self_approved = api.post(
        "/api/v1/platform/remediation/simulate",
        json={
            "action": "restart_workload",
            "target": "consumer",
            "operator_actor": "operator-1",
            "approver_actor": "operator-1",
            "approved": True,
        },
    )
    assert self_approved.status_code == 200
    assert self_approved.json()["outcome"] == "blocked_self_approval"

    api_ok_health_fail = api.post(
        "/api/v1/platform/remediation/simulate",
        json={
            "action": "scale_workload",
            "target": "consumer",
            "current_replicas": 1,
            "desired_replicas": 2,
            "operator_actor": "operator-1",
            "approver_actor": "approver-2",
            "approved": True,
            "api_response_ok": True,
            "unhealthy_checks": ["consumer_lag", "downstream_health"],
        },
    )
    assert api_ok_health_fail.status_code == 200
    assert api_ok_health_fail.json()["outcome"] == "verification_failed"
    assert api_ok_health_fail.json()["recovery_verified"] is False


def test_platform_reports_evaluations_system_and_architecture() -> None:
    api = client()
    reports = api.get("/api/v1/platform/reports")
    assert reports.status_code == 200
    report_payload = reports.json()
    assert len(report_payload["reports"]) == 8
    assert any(report["kind"] == "cost_optimization" for report in report_payload["reports"])

    detail = api.get("/api/v1/platform/reports/detail")
    assert detail.status_code == 200
    detail_payload = detail.json()
    assert detail_payload["cost_snapshot"]["actual_bill"] is False
    assert len(detail_payload["cost_findings"]) >= 3
    assert "# DataPulse Report Bundle" in detail_payload["bundle_markdown"]

    evaluation = api.get("/api/v1/platform/failure-evaluation")
    assert evaluation.status_code == 200
    assert evaluation.json()["simulated"] is True
    assert len(evaluation.json()["scenarios"]) == 15

    eval_md = api.get("/api/v1/platform/failure-evaluation/export")
    assert eval_md.status_code == 200
    assert "# Failure Simulation Evaluation" in eval_md.json()["content"]

    system = api.get("/api/v1/platform/system")
    assert system.status_code == 200
    assert len(system.json()["probes"]) == 4

    arch = api.get("/api/v1/platform/architecture")
    assert arch.status_code == 200
    assert len(arch.json()["security_controls"]) == 3
    assert len(arch.json()["observability_kubernetes"]) == 2
    assert len(arch.json()["terraform_cicd"]) == 2
