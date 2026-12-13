# Feature Specification: Interactive Dependency Topology And End-To-End Triage

## Summary

Upgrade the static component row into an interactive SVG dependency topology map
(`source -> kafka -> consumer -> etl -> dataset -> downstream-service`) and add a
single-click closed-loop auto-triage walkthrough linking all five operational stages.

## Backend Endpoint

- `POST /api/v1/platform/triage/run`:
  - Input: `{ scenario: InvestigationScenarioName, approve_remediation: bool }`.
  - Executes five deterministic stages inside the modular monolith:
    1. Reliability rule evaluation (`evaluate`)
    2. Root cause & downstream blast-radius analysis (`correlate`, `default_graph`)
    3. Grounded `DataOpsOrchestrator` tool execution (`offline` mode)
    4. Approval-gated remediation (`evaluate_policy` + 6-check `RecoveryVerification`
       only when `approve_remediation=True`, otherwise `blocked` by policy)
    5. Post-incident report generation (`ReportingService`)

## Frontend Capabilities

- Accessible, clickable SVG topology map where selecting any node displays its
  blast-radius path, component state, and matching evidence records.
- Interactive End-to-End Triage Story Runner showing every stage transition and
  why disruptive remediation stays blocked unless explicitly approved.
