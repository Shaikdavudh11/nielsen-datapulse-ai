# Interactive Topology And End-To-End Triage Guide

On **Investigations & RCA** (`/investigations`), the **Interactive Dependency Topology**
renders the six-stage pipeline DAG (`source -> kafka -> consumer -> etl -> dataset -> downstream-service`):

- Click any node in the SVG diagram to inspect its blast-radius path, observed state
  (`observed_failure`, `potential_impact`, or intact), and attached evidence records.
- Use **End-to-End Triage Story Mode** (`POST /api/v1/platform/triage/run`) to trace a
  selected scenario across detection, RCA, bounded AI investigation, approval-gated
  remediation, and post-incident report export.
- Toggle **Grant dual-actor approval** off to confirm disruptive actions remain blocked
  until an authorized approver grants approval.
