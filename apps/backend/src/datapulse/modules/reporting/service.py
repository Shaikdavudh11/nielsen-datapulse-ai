import json
from datetime import UTC, datetime
from typing import Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel

from datapulse.modules.incidents.public import IncidentView
from datapulse.modules.investigation.public import InvestigationRun
from datapulse.modules.remediation.public import RemediationAction
from datapulse.modules.reporting.contracts import (
    CostSnapshot,
    ReportBundle,
    ReportDocument,
    ReportKind,
    ReportSection,
)
from datapulse.modules.reporting.finops import cost_optimization_report
from datapulse.modules.telemetry.public import ReliabilitySnapshot, RuleResult


class ReportingService:
    def pipeline_health_report(
        self, snapshot: ReliabilitySnapshot, results: list[RuleResult]
    ) -> ReportDocument:
        breached = [result for result in results if result.status == "breached"]
        unknown = [result for result in results if result.status == "unknown"]
        status = "failed" if breached else ("unknown" if unknown else "healthy")
        return self._document(
            "pipeline_health",
            "Pipeline Health Report",
            snapshot.observed_at,
            "observed",
            False,
            f"Pipeline group {snapshot.group} is {status} based on deterministic rules.",
            (
                ReportSection(
                    title="Rule Status",
                    findings=tuple(
                        f"{result.rule}: {result.status} value={result.value} "
                        f"threshold={result.threshold}"
                        for result in results
                    ),
                    metrics={
                        "breached_rules": len(breached),
                        "unknown_rules": len(unknown),
                        "consumer_lag": snapshot.lag,
                        "consumer_running": snapshot.consumer_running,
                    },
                ),
            ),
        )

    def data_freshness_report(self, snapshot: ReliabilitySnapshot) -> ReportDocument:
        age = (
            (snapshot.observed_at - snapshot.last_processed_at).total_seconds()
            if snapshot.last_processed_at and snapshot.last_processed_at <= snapshot.observed_at
            else None
        )
        finding = (
            f"Latest processed record age is {age:.0f} seconds."
            if age is not None
            else "Freshness evidence is unavailable."
        )
        return self._document(
            "data_freshness",
            "Data Freshness Report",
            snapshot.observed_at,
            "observed",
            False,
            (
                f"Freshness report for group {snapshot.group}; missing evidence "
                "is not treated as healthy."
            ),
            (
                ReportSection(
                    title="Freshness", findings=(finding,), metrics={"age_seconds": age}
                ),
            ),
        )

    def data_quality_report(self, snapshot: ReliabilitySnapshot) -> ReportDocument:
        issues = {
            "schema_drift": snapshot.schema_drift,
            "duplicates": snapshot.duplicates,
            "missing": snapshot.missing,
            "completeness": snapshot.completeness,
        }
        findings = tuple(
            f"{name}: {value if value is not None else 'unknown'}"
            for name, value in issues.items()
        )
        return self._document(
            "data_quality",
            "Data Quality Report",
            snapshot.observed_at,
            "observed",
            False,
            (
                f"Quality report for group {snapshot.group} using available "
                "deterministic measurements."
            ),
            (ReportSection(title="Quality Measurements", findings=findings, metrics=issues),),
        )

    def incident_timeline_report(
        self, incident: IncidentView, history: list[dict[str, object]]
    ) -> ReportDocument:
        transitions = [
            f"{item.get('observed_at', 'unknown')}: {item.get('transition', 'unknown')}"
            for item in history[:50]
        ]
        return self._document(
            "incident_timeline",
            "Incident Timeline Report",
            incident.last_seen_at,
            "observed",
            False,
            (
                f"Incident {incident.id} is {incident.status}; timeline uses "
                "persisted incident events."
            ),
            (
                ReportSection(
                    title="Timeline",
                    findings=tuple(transitions) or ("No incident events available.",),
                    metrics={
                        "event_count": len(history),
                        "severity": incident.severity,
                        "rule": incident.rule,
                    },
                ),
            ),
        )

    def root_cause_report(self, run: InvestigationRun) -> ReportDocument:
        analysis = run.report.analysis if run.report else None
        if analysis is None:
            findings: tuple[str, ...] = (
                "No root cause analysis is attached to this investigation.",
            )
            assessment = "undetermined"
        else:
            findings = tuple(
                f"{cause.mechanism}: score={cause.score} probable={cause.probable}"
                for cause in analysis.ranked_causes[:5]
            ) or ("No ranked causes were produced.",)
            assessment = analysis.assessment
        return self._document(
            "root_cause",
            "Root Cause Report",
            run.finished_at or run.created_at,
            "observed",
            False,
            (
                f"Root cause assessment is {assessment}; causes remain "
                "evidence-backed hypotheses."
            ),
            (ReportSection(title="Ranked Causes", findings=findings),),
        )

    def remediation_report(self, action: RemediationAction) -> ReportDocument:
        findings = tuple(
            f"{event.occurred_at.isoformat()}: {event.transition}" for event in action.events
        ) or ("No action events are available.",)
        return self._document(
            "remediation",
            "Remediation Report",
            action.execution.executed_at if action.execution else action.created_at,
            "observed",
            False,
            f"Remediation action {action.action} for {action.target} is {action.state}.",
            (
                ReportSection(
                    title="Action History",
                    findings=findings,
                    metrics={
                        "requires_approval": action.policy.requires_approval,
                        "disruptive": action.policy.disruptive,
                        "approved": action.approval is not None,
                    },
                ),
            ),
        )

    def recovery_verification_report(self, action: RemediationAction) -> ReportDocument:
        verification = action.verification
        if verification is None:
            findings: tuple[str, ...] = ("Recovery verification has not run.",)
            successful = False
            generated_at = action.created_at
        else:
            findings = tuple(
                f"{check.name}: {check.status} ({check.evidence})"
                for check in verification.checks
            )
            successful = verification.successful
            generated_at = verification.checked_at
        return self._document(
            "recovery_verification",
            "Recovery Verification Report",
            generated_at,
            "observed",
            False,
            (
                "Recovery is verified by health checks, not by API success."
                if successful
                else "Recovery is not verified; API success alone is insufficient."
            ),
            (
                ReportSection(
                    title="Recovery Checks",
                    findings=findings,
                    metrics={
                        "successful": successful,
                        "api_response_ok": verification.api_response_ok
                        if verification
                        else None,
                    },
                ),
            ),
        )

    def cost_optimization_report(self, snapshot: CostSnapshot) -> ReportDocument:
        return cost_optimization_report(snapshot)

    def bundle(self, reports: list[ReportDocument]) -> ReportBundle:
        return ReportBundle(
            generated_at=datetime.now(UTC),
            reports=tuple(reports),
            limitations=(
                "Reports reflect available bounded evidence and may be partial.",
                "Simulated FinOps estimates are not actual AWS bills.",
            ),
        )

    def export(self, document: ReportDocument | ReportBundle, fmt: str) -> str:
        if fmt == "json":
            return document.model_dump_json(indent=2)
        if fmt == "markdown":
            return _markdown(document)
        raise ValueError("Unsupported report format")

    def _document(
        self,
        kind: ReportKind,
        title: str,
        generated_at: datetime,
        source: Literal["observed", "simulation", "mixed"],
        simulated: bool,
        summary: str,
        sections: tuple[ReportSection, ...],
    ) -> ReportDocument:
        return ReportDocument(
            report_id=uuid5(
                NAMESPACE_URL, f"datapulse:report:{kind}:{generated_at.isoformat()}"
            ),
            kind=kind,
            title=title,
            generated_at=generated_at,
            source=source,
            simulated=simulated,
            summary=summary,
            sections=sections,
        )


def _markdown(document: ReportDocument | ReportBundle) -> str:
    if isinstance(document, ReportBundle):
        lines = [
            "# DataPulse Report Bundle",
            "",
            f"Generated at: {document.generated_at.isoformat()}",
            "",
        ]
        for report in document.reports:
            lines.append(f"## {report.title}")
            lines.append(report.summary)
            lines.append("")
        if document.limitations:
            lines.extend(
                ["## Limitations", *[f"- {item}" for item in document.limitations]]
            )
        return "\n".join(lines).strip() + "\n"
    lines = [
        f"# {document.title}",
        "",
        f"Generated at: {document.generated_at.isoformat()}",
        f"Source: {document.source}",
        f"Simulated: {str(document.simulated).lower()}",
        "",
        document.summary,
        "",
    ]
    for section in document.sections:
        lines.extend([f"## {section.title}", ""])
        lines.extend(f"- {finding}" for finding in section.findings)
        if section.metrics:
            lines.append("")
            lines.append("Metrics:")
            lines.extend(
                f"- {key}: {_render(value)}" for key, value in section.metrics.items()
            )
        if section.limitations:
            lines.append("")
            lines.append("Limitations:")
            lines.extend(f"- {item}" for item in section.limitations)
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def _render(value: object) -> str:
    if isinstance(value, BaseModel):
        return value.model_dump_json()
    if isinstance(value, dict | list | tuple):
        return json.dumps(value, sort_keys=True)
    return str(value)
