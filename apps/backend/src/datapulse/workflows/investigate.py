"""One application workflow; persistence transactions finish before tool/provider I/O."""

from uuid import UUID, uuid4

from datapulse.adapters.investigation_kubernetes import KubernetesEvidenceReader
from datapulse.adapters.investigation_openai import OpenAIInvestigationProvider
from datapulse.adapters.objects import ObjectStore
from datapulse.core.config import Settings
from datapulse.core.database import Database
from datapulse.modules.investigation.orchestrator import (
    DataOpsOrchestrator,
    Provider,
    question_intent,
)
from datapulse.modules.investigation.public import InvestigationRun, InvestigationService
from datapulse.workflows.investigation_evidence import ApplicationEvidenceSource, WorkloadReader


def investigate(
    database: Database,
    settings: Settings,
    incident_id: UUID,
    question: str,
    investigation_id: UUID | None = None,
    workloads: WorkloadReader | None = None,
    provider: Provider | None = None,
) -> InvestigationRun:
    if settings.environment == "production":
        raise ValueError("Hosted investigation requires the identity phase")
    source = ApplicationEvidenceSource(
        database,
        settings,
        incident_id,
        workloads or KubernetesEvidenceReader(settings.investigation.kubernetes_enabled),
        ObjectStore(settings) if settings.object_endpoint else None,
    )
    intent = question_intent(question, source.incident.rule)
    if provider is None and settings.investigation.provider == "openai":
        provider = OpenAIInvestigationProvider(settings)
    service = InvestigationService(database)
    run_id = investigation_id or uuid4()
    service.start(run_id, incident_id, question, intent, settings)
    report = DataOpsOrchestrator(
        settings.investigation, settings.reliability, source, provider
    ).run(
        run_id,
        incident_id,
        question,
        source.baseline,
    )
    service.finish(report)
    return service.get(run_id)
