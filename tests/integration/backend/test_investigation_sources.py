"""Application tools use actual persisted incidents/telemetry and a fixed resource scope."""

from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy import text

from datapulse.adapters.investigation_kubernetes import KubernetesEvidenceReader
from datapulse.core.config import Settings
from datapulse.modules.incidents.public import IncidentService
from datapulse.modules.telemetry.etl import DatasetRequest, EventRef
from datapulse.modules.telemetry.jobs import JobRepository
from datapulse.modules.telemetry.processing import DatasetService
from datapulse.modules.telemetry.public import collect_snapshot
from datapulse.modules.telemetry.repository import TelemetryRepository
from datapulse.workflows.investigation_evidence import ApplicationEvidenceSource


@pytest.fixture
def source(database):
    db, _, url = database
    settings = Settings(database_url=url)
    group = "investigation-" + uuid4().hex
    request = DatasetRequest(
        job_id=uuid4(), events=[EventRef(source_id="synthetic-source-1", event_id=uuid4())]
    )
    jobs = JobRepository(db)
    jobs.submit(request)
    assert DatasetService(jobs, Mock()).run(request.job_id)["state"] == "failed"
    TelemetryRepository(db).heartbeat(group, "running", 1, 1301, 0, 0)
    snapshot = collect_snapshot(db, group, settings.reliability, request.job_id)
    with db.transaction() as session:
        report = IncidentService(session).evaluate(snapshot, settings.reliability)
    incident_id = next(d.incident_id for d in report.decisions if d.result.rule == "etl_failure")
    return ApplicationEvidenceSource(db, settings, incident_id, KubernetesEvidenceReader(False))


def test_scoped_pipeline_kafka_etl_and_unconfigured_kubernetes(source):
    assert source.baseline.status == "historical"
    assert source.baseline.data.result.rule == "etl_failure"
    pipeline = source.get("pipeline")
    assert pipeline.data.snapshot.missing == 1
    assert pipeline.data.snapshot.job_id == source.incident.job_id
    assert pipeline.observed_at <= pipeline.collected_at
    kafka = source.get("kafka")
    assert kafka.status == "available" and kafka.data.snapshot.lag == 1301
    job = source.get("etl").data.job
    assert job.state == "failed" and job.history[-1].code == "incomplete_input"
    assert "output_key" not in job.model_dump_json()
    assert source.get("kubernetes").reason == "not_configured"


def test_stale_consumer_not_treated_as_current_evidence(source):
    with source.database.transaction() as session:
        session.execute(
            text(
                "UPDATE telemetry_consumers SET heartbeat_at=now()-interval '60 seconds' "
                "WHERE group_id=:group"
            ),
            {"group": source.incident.group},
        )
    assert source.get("kafka").status == "stale"


def test_unknown_incident_rejected_without_open_scope(database):
    db, _, url = database
    with pytest.raises(KeyError):
        ApplicationEvidenceSource(
            db, Settings(database_url=url), uuid4(), KubernetesEvidenceReader(False)
        )
