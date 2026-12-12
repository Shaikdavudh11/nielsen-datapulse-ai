"""Acceptance demonstration: real PostgreSQL, simulated provider/Kubernetes transport."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from unittest.mock import Mock
from uuid import uuid4

from sqlalchemy import func, select

from datapulse.adapters.investigation_kubernetes import project_pods
from datapulse.core.config import Settings
from datapulse.modules.audit.models import AuditLog
from datapulse.modules.incidents.public import IncidentService
from datapulse.modules.investigation.contracts import Evidence, EvidenceData
from datapulse.modules.investigation.orchestrator import DataOpsOrchestrator, question_intent
from datapulse.modules.investigation.public import InvestigationService
from datapulse.modules.telemetry.etl import DatasetRequest, EventRef
from datapulse.modules.telemetry.jobs import JobRepository
from datapulse.modules.telemetry.processing import DatasetService
from datapulse.modules.telemetry.public import collect_snapshot
from datapulse.modules.telemetry.repository import TelemetryRepository
from datapulse.workflows.investigate import investigate
from datapulse.workflows.investigation_evidence import ApplicationEvidenceSource


def scenario(database):
    db, _, url = database
    settings = Settings(database_url=url)
    group = "demo-" + uuid4().hex
    manifest = DatasetRequest(
        job_id=uuid4(), events=[EventRef(source_id="synthetic-source-1", event_id=uuid4())]
    )
    jobs = JobRepository(db)
    jobs.submit(manifest)
    assert DatasetService(jobs, Mock()).run(manifest.job_id)["state"] == "failed"
    TelemetryRepository(db).heartbeat(group, "running", 1, 1500, 0, 0)
    snapshot = collect_snapshot(db, group, settings.reliability, manifest.job_id)
    with db.transaction() as session:
        report = IncidentService(session).evaluate(snapshot, settings.reliability)
    incident_id = next(d.incident_id for d in report.decisions if d.result.rule == "etl_failure")
    return db, settings, incident_id


def reader():
    now = datetime.now(UTC)
    projected = project_pods(
        {
            "metadata": {},
            "items": [
                {
                    "metadata": {"namespace": "datapulse", "labels": {"app": "consumer"}},
                    "status": {
                        "conditions": [{"type": "Ready", "status": "False"}],
                        "containerStatuses": [
                            {
                                "restartCount": 2,
                                "state": {"waiting": {"reason": "CrashLoopBackOff"}},
                            }
                        ],
                    },
                }
            ],
        }
    )
    result = Mock()
    result.read.return_value = Evidence.create(
        source="kubernetes",
        observed_at=now,
        collected_at=now,
        status="available",
        reason="collected",
        data=EvidenceData(workloads=projected),
    )
    return result


def test_question_invokes_controlled_tools_and_persists_grounded_model_assistance(
    database, monkeypatch
):
    db, offline, incident_id = scenario(database)
    settings = Settings(
        database_url=offline.database_url,
        openai_api_key="synthetic-test-key",
        investigation=dict(
            provider="openai",
            live_enabled=True,
            model="simulated-provider-model",
            input_usd_per_million=1,
            output_usd_per_million=1,
            max_cost_usd=1,
        ),
    )
    calls = []

    def simulated_transport(host, path, headers, body, timeout):
        assert (host, path) == ("api.openai.com", "/v1/responses")
        request = json.loads(body)
        assert "private-question-canary" not in body.decode()
        calls.append(request)
        if len(calls) == 1:
            output = [dict(type="function_call", name="kubernetes", arguments="{}")]
        else:
            context = json.loads(request["input"][0]["content"])
            assert any(e["source"] == "kubernetes" for e in context["evidence"])
            selection = dict(
                prioritized_finding_ids=[f["id"] for f in context["findings"][:3]],
                hypothesis_codes=["input_arrival_gap", "workload_instability"],
            )
            output = [
                dict(type="message", content=[dict(type="output_text", text=json.dumps(selection))])
            ]
        return json.dumps(
            dict(status="completed", usage=dict(input_tokens=100, output_tokens=40), output=output)
        ).encode()

    monkeypatch.setattr("datapulse.adapters.investigation_openai.request", simulated_transport)
    run = investigate(
        db,
        settings,
        incident_id,
        "Why did ETL fail, and is Kafka lag elevated? private-question-canary",
        workloads=reader(),
    )
    report = run.report
    assert len(calls) == 2 and report.mode == "model_assisted"
    assert report.tool_trace == ["pipeline", "etl", "kafka", "kubernetes"]
    assert report.root_cause == "undetermined" and report.state == "partial"
    assert any("incomplete_input" in f.text for f in report.findings)
    assert any("1500" in f.text for f in report.findings if f.capability == "kafka")
    assert any(
        "0/1" in f.text and "2 recorded" in f.text
        for f in report.findings
        if f.capability == "kubernetes"
    )
    assert all(f.evidence_id in {e.id for e in report.evidence} for f in report.findings)
    assert report.input_tokens == 200 and report.output_tokens == 80 and report.usage_complete
    assert "private-question-canary" not in run.model_dump_json()
    assert "synthetic-test-key" not in run.model_dump_json()
    assert InvestigationService(db).get(run.id) == run
    with db.transaction() as session:
        assert IncidentService(session).get(incident_id).status == "open"
    print(
        json.dumps(
            dict(
                verification="simulated provider and Kubernetes; real PostgreSQL/domain execution",
                state=report.state,
                mode=report.mode,
                tools=report.tool_trace,
                root_cause=report.root_cause,
                observed_findings=[
                    f.text
                    for f in report.findings
                    if f.capability in {"kafka", "etl", "kubernetes"}
                ],
                hypotheses=[h.code for h in report.hypotheses],
            ),
            indent=2,
        )
    )


def test_concurrent_finalization_records_one_result_and_one_finish_audit(database):
    db, settings, incident_id = scenario(database)
    source = ApplicationEvidenceSource(db, settings, incident_id, reader())
    service, run_id, question = InvestigationService(db), uuid4(), "Why did ETL fail?"
    service.start(
        run_id, incident_id, question, question_intent(question, source.incident.rule), settings
    )
    report = DataOpsOrchestrator(settings.investigation, settings.reliability, source).run(
        run_id, incident_id, question, source.baseline
    )
    barrier = Barrier(2)

    def finish(_):
        barrier.wait(timeout=5)
        try:
            service.finish(report)
            return "finished"
        except ValueError:
            return "already_final"

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert set(executor.map(finish, range(2))) == {"finished", "already_final"}
    with db.transaction() as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(AuditLog)
                .where(AuditLog.resource_id == run_id, AuditLog.action != "investigation.started")
            )
            == 1
        )
