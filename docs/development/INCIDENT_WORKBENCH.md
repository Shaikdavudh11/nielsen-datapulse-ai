# Incident Workbench And RBAC Guide

The **Incident Workbench** (`/workbench`) connects the reliability, investigation,
remediation, and append-only audit modules into a single closed-loop workflow.

## Workspace Roles

Use the **Active Role** switcher at the top of `/workbench` to test RBAC boundaries:

| Role | Allowed actions | Blocked actions |
| --- | --- | --- |
| `viewer` | Inspect incidents, actions, and audit log | Opening incidents, proposing or approving actions |
| `operator` | Open incidents, run investigations, propose actions | Approving/rejecting or self-approving actions |
| `approver` | Approve/reject actions proposed by a different actor and verify recovery | Approving or executing actions they proposed themselves |

## Closed-Loop Walkthrough

1. Switch role to **Operator** (`operator-alice`).
2. Trigger an incident preset (for example, `Consumer lag` or `ETL failure`).
3. Run a grounded investigation on the open incident.
4. Propose a disruptive remediation (such as `restart_workload` on `consumer`).
5. Try approving while still **Operator** (or as **Approver** with the same actor ID)
   to verify that RBAC and self-approval checks return `403`.
6. Switch to **Approver** (`approver-bob`), approve the proposal, and observe all
   six recovery checks pass, resolving the incident and appending immutable audit events.

## Persistence Behavior

- With `DATAPULSE_DATABASE_URL` configured and migrations `0001`–`0009` applied,
  state persists in PostgreSQL (`persistence_mode: "postgresql"`).
- Without a database configured, the workbench runs in explicit in-memory demo mode
  (`persistence_mode: "memory_demo"`) with a **Reset Demo** action.
