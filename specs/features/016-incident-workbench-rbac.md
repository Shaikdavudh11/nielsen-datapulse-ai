# Feature Specification: Stateful Incident Workbench And RBAC Roles

## Summary

Expose a stateful closed-loop DataOps workbench inside the existing modular monolith
so operators and reviewers can walk through the full incident lifecycle from the UI:
open incident -> grounded investigation -> remediation proposal -> dual-actor approval
-> six-check recovery verification -> incident resolution -> append-only audit log.

## Persistence Modes

1. `postgresql`: When `DATAPULSE_DATABASE_URL` is configured on the FastAPI app,
   reads and writes flow through `IncidentService`, `InvestigationService`,
   `RemediationService`, and `AuditService` inside PostgreSQL transactions.
2. `memory_demo`: When no database is configured (standalone local UI preview or
   database-free tests), an isolated `app.state` in-memory store enforces the same
   state machine, dual-actor constraints, and append-only audit list. The API response
   explicitly reports `persistence_mode` and never masks simulation as live database state.

## Workspace RBAC Role Enforcement

Requests supply `X-Datapulse-Role` (`viewer`, `operator`, or `approver`) and an
optional `X-Datapulse-Actor` identifier (defaulting to a role-scoped actor ID).
This workspace role selector is explicitly labeled as local RBAC demonstration, not
production OIDC authentication.

- `viewer`: read-only access to `/api/v1/platform/workbench`; mutations return `403`.
- `operator`: can open incidents, run investigations, and propose remediation actions;
  cannot approve or reject remediation actions (`403`).
- `approver`: can open incidents, run investigations, propose actions, and approve or
  reject proposals made by a different actor. Self-approval (`approver_actor == created_by`)
  is rejected with `403` for disruptive actions.

## Recovery And Resolution Gate

Approving a disruptive remediation action runs bounded simulation execution and all
six required `RecoveryCheck` validations. Only when all six checks report `healthy`
does the action enter `succeeded` and resolve the linked incident (`status = "resolved"`).
API `200 OK` alone with any unhealthy check sets the action to `verification_failed`
and keeps the incident `open`.
