"""Deterministic operator investigation in the existing application and run history."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.core.investigation_config import InvestigationConfig
from datapulse.modules.catalog.public import GraphService
from datapulse.modules.incidents.public import IncidentService
from datapulse.modules.investigation.contracts import Capability
from datapulse.modules.investigation.public import (
    InvestigationReport,
    InvestigationRun,
    InvestigationService,
)
from datapulse.modules.investigation.root_cause import correlate
from datapulse.workflows.root_cause_evidence import RULE_SIGNALS, collect


def analyze(
    database: Database, settings: Settings, incident_id: UUID, graph_version: int = 1
) -> InvestigationRun:
    if settings.environment == "production":
        raise ValueError("Hosted investigation requires the identity phase")
    graph = GraphService(database).get(graph_version)
    with database.transaction() as session:
        incident = IncidentService(session).get(incident_id)
    primary = RULE_SIGNALS[incident.rule][0]
    graph.paths_from(primary)  # Validate target before starting a durable run.
    service, run_id = InvestigationService(database), uuid4()
    intent: list[Capability] = ["pipeline", "kafka", "etl", "kubernetes"]
    # RCA never uses provider free text or consumes paid model tokens.
    offline = settings.model_copy(update={"investigation": InvestigationConfig()})
    service.start(run_id, incident_id, "Root cause and downstream impact analysis", intent, offline)
    bundle = collect(database, settings, incident)
    analysis = correlate(
        graph,
        bundle,
        primary,
        incident.group,
        incident.job_id,
        incident.opened_at,
        datetime.now(UTC),
        settings.root_cause,
    )
    service.finish(
        InvestigationReport(
            investigation_id=run_id,
            incident_id=incident_id,
            intent=intent,
            state="completed"
            if len(analysis.limitations) == 1 and analysis.assessment == "probable"
            else "partial",
            mode="offline",
            model=None,
            root_cause=analysis.assessment,
            analysis=analysis,
            evidence=[],
            findings=[],
            prioritized_finding_ids=[],
            hypotheses=[],
            limitations=analysis.limitations,
            tool_trace=[],
            input_tokens=0,
            output_tokens=0,
            usage_complete=True,
        )
    )
    return service.get(run_id)
