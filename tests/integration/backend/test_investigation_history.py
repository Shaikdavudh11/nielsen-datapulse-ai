"""Persisted synthetic incident -> operator question -> evidence-based investigation."""

import io
import json
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from datapulse.adapters.investigation_kubernetes import KubernetesEvidenceReader
from datapulse.core.config import Settings
from datapulse.modules.audit.models import AuditLog
from datapulse.modules.incidents.public import IncidentService
from datapulse.modules.investigation.models import Investigation
from datapulse.modules.investigation.orchestrator import DataOpsOrchestrator, question_intent
from datapulse.modules.investigation.public import InvestigationService
from datapulse.modules.telemetry.etl import DatasetRequest, EventRef
from datapulse.modules.telemetry.jobs import JobRepository
from datapulse.modules.telemetry.processing import DatasetService
from datapulse.modules.telemetry.public import collect_snapshot
from datapulse.modules.telemetry.repository import TelemetryRepository
from datapulse.workflows.investigate import investigate
from datapulse.workflows.investigation_evidence import ApplicationEvidenceSource


@pytest.fixture
def scenario(database):
    db, _, url = database
    settings = Settings(database_url=url)
    group = "investigate-" + uuid4().hex
    request = DatasetRequest(
        job_id=uuid4(), events=[EventRef(source_id="synthetic-source-1", event_id=uuid4())]
    )
    jobs = JobRepository(db)
    jobs.submit(request)
    assert DatasetService(jobs, Mock()).run(request.job_id)["state"] == "failed"
    TelemetryRepository(db).heartbeat(group, "running", 1, 1201, 0, 0)
    snapshot = collect_snapshot(db, group, settings.reliability, request.job_id)
    with db.transaction() as session:
        evaluated = IncidentService(session).evaluate(snapshot, settings.reliability)
    incident_id = next(d.incident_id for d in evaluated.decisions if d.result.rule == "etl_failure")
    return db, settings, incident_id


def test_operator_question_has_grounded_findings_history_and_atomic_audit(scenario):
    db, settings, incident_id = scenario
    run = investigate(
        db, settings, incident_id, "Why did ETL fail and is Kafka lag high? private-canary"
    )
    assert run.state == "partial"  # coverage and unpublished dataset gaps are explicit
    assert run.report.mode == "offline" and run.report.root_cause == "undetermined"
    assert "private-canary" not in run.model_dump_json()
    assert any("incomplete_input" in f.text for f in run.report.findings)
    assert any("1201" in f.text for f in run.report.findings if f.capability == "kafka")
    assert all(f.evidence_id in {e.id for e in run.report.evidence} for f in run.report.findings)
    assert InvestigationService(db).get(run.id) == run
    assert InvestigationService(db).recent(incident_id)[0]["id"] == str(run.id)
    with db.transaction() as session:
        assert IncidentService(session).get(incident_id).status == "open"
        audit = list(session.scalars(select(AuditLog).where(AuditLog.resource_id == run.id)))
        assert {row.action for row in audit} == {"investigation.started", "investigation.partial"}
        assert all(row.request_id == run.id for row in audit)
    with pytest.raises(ValueError):
        investigate(db, settings, incident_id, "Why?", investigation_id=run.id)
    assert InvestigationService(db).get(run.id) == run


def test_provider_failure_preserves_completed_history_with_partial_evidence(scenario):
    db, settings, incident_id = scenario
    provider = Mock()
    provider.turn.side_effect = TimeoutError("sensitive provider error")
    run = investigate(db, settings, incident_id, "Investigate ETL", provider=provider)
    assert run.state == "partial" and run.report.mode == "fallback"
    assert run.report.findings and run.report.usage_complete is False
    assert "sensitive provider error" not in run.model_dump_json()


def test_start_and_finish_audit_failure_roll_back(scenario):
    db, settings, incident_id = scenario
    service = InvestigationService(db)
    run_id = uuid4()
    source = ApplicationEvidenceSource(db, settings, incident_id, KubernetesEvidenceReader(False))
    intent = question_intent("Why did ETL fail?", source.incident.rule)
    with (
        patch("datapulse.modules.investigation.service.record_event", side_effect=RuntimeError()),
        pytest.raises(RuntimeError),
    ):
        service.start(run_id, incident_id, "Why did ETL fail?", intent, settings)
    with db.transaction() as session:
        assert session.get(Investigation, run_id) is None
    service.start(run_id, incident_id, "Why did ETL fail?", intent, settings)
    report = DataOpsOrchestrator(settings.investigation, settings.reliability, source).run(
        run_id, incident_id, "Why did ETL fail?", source.baseline
    )
    with (
        patch("datapulse.modules.investigation.service.record_event", side_effect=RuntimeError()),
        pytest.raises(RuntimeError),
    ):
        service.finish(report)
    assert service.get(run_id).state == "running" and service.get(run_id).report is None
    service.finish(report)
    with pytest.raises(ValueError):
        service.finish(report)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE investigations SET state='running', report=NULL, finished_at=NULL WHERE id=:id",
        "DELETE FROM investigations WHERE id=:id",
        "TRUNCATE investigations",
    ],
)
def test_finalized_history_cannot_be_rewritten_or_removed(scenario, statement):
    db, settings, incident_id = scenario
    run = investigate(db, settings, incident_id, "Explain this ETL incident")
    with pytest.raises(DBAPIError), db.transaction() as session:
        session.execute(text(statement), {"id": run.id})
    assert InvestigationService(db).get(run.id) == run


def test_running_scope_is_immutable_and_crashed_run_remains_visible(scenario):
    db, settings, incident_id = scenario
    service = InvestigationService(db)
    run_id = uuid4()
    service.start(run_id, incident_id, "Why?", ["pipeline", "etl"], settings)
    with pytest.raises(DBAPIError), db.transaction() as session:
        session.execute(
            text("UPDATE investigations SET question_sha256='changed' WHERE id=:id"), {"id": run_id}
        )
    assert service.get(run_id).state == "running"
    with pytest.raises(ValueError):
        service.start(run_id, incident_id, "Why?", ["pipeline", "etl"], settings)


def test_cli_ask_show_list_and_unknown_target(scenario, monkeypatch, capsys):
    from datapulse.investigation_cli import main

    _, _, incident_id = scenario
    monkeypatch.setattr("sys.stdin", io.StringIO("Why did the ETL job fail?"))
    monkeypatch.setattr("sys.argv", ["investigation", "ask", str(incident_id)])
    main()
    run = json.loads(capsys.readouterr().out)
    assert run["report"]["root_cause"] == "undetermined"
    assert any("incomplete_input" in f["text"] for f in run["report"]["findings"])
    monkeypatch.setattr("sys.argv", ["investigation", "show", run["id"]])
    main()
    assert json.loads(capsys.readouterr().out) == run
    monkeypatch.setattr("sys.argv", ["investigation", "list", "--incident-id", str(incident_id)])
    main()
    assert json.loads(capsys.readouterr().out)["investigations"][0]["id"] == run["id"]
    monkeypatch.setattr(
        "sys.argv", ["investigation", "ask", str(uuid4()), "--question", "private-canary"]
    )
    with pytest.raises(SystemExit, match="check scope"):
        main()
    assert "private-canary" not in capsys.readouterr().out


def test_report_scope_mismatch_is_rejected(scenario):
    db, settings, incident_id = scenario
    run = investigate(db, settings, incident_id, "ETL")
    service = InvestigationService(db)
    next_id = uuid4()
    service.start(next_id, incident_id, "ETL", run.intent, settings)
    with pytest.raises(ValueError):
        service.finish(
            run.report.model_copy(update={"investigation_id": next_id, "incident_id": uuid4()})
        )
    assert service.get(next_id).state == "running"
    with db.transaction() as session:
        assert session.scalar(select(func.count()).select_from(Investigation)) >= 1
