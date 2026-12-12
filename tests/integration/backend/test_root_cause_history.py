import io
import json
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from datapulse.core.config import Settings
from datapulse.modules.catalog.public import GraphService, default_graph
from datapulse.modules.incidents.public import IncidentService
from datapulse.modules.investigation.public import InvestigationReport, InvestigationService
from datapulse.modules.telemetry.etl import DatasetRequest, EventRef
from datapulse.modules.telemetry.jobs import JobRepository
from datapulse.modules.telemetry.processing import DatasetService
from datapulse.modules.telemetry.public import (
    KINDS,
    Coverage,
    Signal,
    SignalBundle,
    collect_snapshot,
)
from datapulse.workflows.root_cause import analyze


@pytest.fixture
def scenario(database):
    db, _, url = database
    settings = Settings(database_url=url)
    request = DatasetRequest(
        job_id=uuid4(), events=[EventRef(source_id="synthetic-source-1", event_id=uuid4())]
    )
    jobs = JobRepository(db)
    jobs.submit(request)
    assert DatasetService(jobs, Mock()).run(request.job_id)["state"] == "failed"
    snapshot = collect_snapshot(db, "rca-" + uuid4().hex, settings.reliability, request.job_id)
    with db.transaction() as session:
        service = IncidentService(session)
        evaluated = service.evaluate(snapshot, settings.reliability)
        incident = service.get(
            next(d.incident_id for d in evaluated.decisions if d.result.rule == "etl_failure")
        )
    GraphService(db).register(default_graph())
    return db, settings, incident


def simulated_bundle(incident):
    signals = []
    for component, kind, code, offset in (
        ("consumer", "kubernetes_event", "oom_killed", -30),
        ("consumer", "log", "consumer_failed", -25),
        ("etl", "etl_history", "etl_failed", 0),
    ):
        signals.append(
            Signal(
                kind=kind,
                component=component,
                code=code,
                observed_at=incident.opened_at + timedelta(seconds=offset),
                collected_at=datetime.now(UTC),
                group=incident.group,
                reference="fixture:event",
                origin="simulation",
            )
        )
    return SignalBundle(
        signals=tuple(signals),
        origin="simulation",
        coverage=tuple(Coverage(kind=k, status="available", reason="collected") for k in KINDS),
    )


def test_report_keeps_graph_evidence_scope_and_atomic_immutable_history(scenario):
    db, settings, incident = scenario
    with (
        patch("datapulse.workflows.root_cause.collect", return_value=simulated_bundle(incident)),
        patch(
            "datapulse.adapters.investigation_openai.OpenAIInvestigationProvider.turn"
        ) as provider,
    ):
        run = analyze(db, settings, incident.id)
    provider.assert_not_called()
    assert run.report.root_cause == "probable" and run.report.analysis.origin == "simulation"
    assert run.report.analysis.ranked_causes[0].mechanism == "memory_exhaustion"
    assert run.report.analysis.graph_digest == default_graph().digest()
    assert run.report.input_tokens == run.report.output_tokens == 0
    assert run.configuration["root_cause"] == settings.root_cause.model_dump(mode="json")
    GraphService(db).register(default_graph().model_copy(update={"version": 2, "complete": False}))
    assert InvestigationService(db).get(run.id) == run
    with pytest.raises(DBAPIError), db.transaction() as session:
        session.execute(text("UPDATE investigations SET report='{}' WHERE id=:id"), {"id": run.id})
    with db.transaction() as session:
        assert IncidentService(session).get(incident.id).status == "open"
    altered = run.report.model_dump()
    altered["root_cause"] = "undetermined"
    with pytest.raises(ValidationError):
        InvestigationReport.model_validate(altered)
    # Older reports remain readable without the additive analysis field.
    altered.pop("analysis")
    assert InvestigationReport.model_validate(altered).analysis is None


def test_real_saved_etl_evidence_and_source_gaps_are_persisted(scenario):
    db, settings, incident = scenario
    run = analyze(db, settings, incident.id)
    assert run.state == "partial" and run.report.mode == "offline"
    analysis = run.report.analysis
    assert analysis.origin == "observed"
    assert any(s.code == "input_missing" for s in analysis.evidence.signals)
    assert all(s.job_id in {None, incident.job_id} for s in analysis.evidence.signals)
    assert any(
        limitation == "kubernetes_event:not_configured" for limitation in analysis.limitations
    )
    assert (
        next(n for n in analysis.impact.affected if n.component == "downstream-service").state
        == "potential_impact"
    )
    assert InvestigationService(db).get(run.id) == run


def test_operator_graph_and_analysis_commands(scenario, monkeypatch, capsys):
    from datapulse.investigation_cli import main

    _, _, incident = scenario
    monkeypatch.setattr("sys.argv", ["investigate", "graph-init"])
    main()
    graph = json.loads(capsys.readouterr().out)
    assert graph["digest"] == default_graph().digest()
    monkeypatch.setattr("sys.argv", ["investigate", "graph-show"])
    main()
    assert json.loads(capsys.readouterr().out) == graph
    next_graph = default_graph().model_copy(update={"version": 3})
    monkeypatch.setattr("sys.stdin", io.StringIO(next_graph.model_dump_json()))
    monkeypatch.setattr("sys.argv", ["investigate", "graph-register"])
    main()
    assert json.loads(capsys.readouterr().out)["graph"]["version"] == 3
    monkeypatch.setattr(
        "sys.argv", ["investigate", "analyze", str(incident.id), "--graph-version", "3"]
    )
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["report"]["analysis"]["graph"]["version"] == 3
    monkeypatch.setattr("sys.argv", ["investigate", "show", result["id"]])
    main()
    assert json.loads(capsys.readouterr().out) == result
    monkeypatch.setattr("sys.stdin", io.StringIO("x" * 65537))
    monkeypatch.setattr("sys.argv", ["investigate", "graph-register"])
    with pytest.raises(SystemExit):
        main()
