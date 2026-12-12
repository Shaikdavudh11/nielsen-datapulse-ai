# Safe remediation and recovery verification

The remediation feature implements approval-controlled operational action records
inside the modular monolith. It does not add a business microservice, shell access,
unbounded Kubernetes mutation, or model-authoritative execution path. This is a
synthetic portfolio workflow and never a claim about Nielsen infrastructure.

## Scope and ownership

Remediation owns action policies, proposals, approval state, execution history and
post-action recovery verification. It consumes incident and investigation identity
only by stable IDs and writes audit records through the audit public interface.
Adapters that actually restart, scale, retry, reprocess or notify are bounded
executor ports supplied by the application composition layer.

Supported action kinds are:

- `restart_workload`
- `retry_processing_job`
- `scale_workload`
- `reprocess_records`
- `notify_operators`

Disruptive actions require human approval before execution. The requester cannot
approve or execute their own disruptive action. Operator notifications are
non-disruptive, but still require an authenticated proposal permission and leave
the same history/audit trail.

## Policies and authorization

Policies are versioned, deterministic and deny by default. Targets are allowlisted:
consumer/API/frontend workloads may restart or scale, processing jobs may retry by
fixed job ID, DLQ records may be reprocessed within a record-count ceiling, and
notifications may target only controlled operator channels. Scale and reprocess
limits are part of the recorded policy snapshot.

Permissions are explicit:

- `remediation.propose`
- `remediation.approve`
- `remediation.execute`

The model has no executor capability. Any future AI workflow may propose a bounded
action for review, but it must not execute disruptive actions without the recorded
approval.

## Recovery verification

Execution success is not recovery. After an accepted action, verification must
collect all six health dimensions:

- pipeline health
- consumer lag
- data freshness
- processing success
- data completeness
- downstream service health

Every required check must be healthy. A successful provider/API response by itself
keeps the action in `verification_failed` if health evidence remains unhealthy or
unknown.

## Persistence

Migration `0009` introduces remediation action records and append-only action
events. Proposals, approvals, execution starts, failures and verification outcomes
are auditable. Execution results store the provider category, bounded message,
API response marker and rollback or recovery procedure where applicable.

## Acceptance

Unit and integration tests cover policy rejection, missing approval, self-approval
or self-execution prevention, successful verified recovery, failed verification
despite API success, append-only history and audit. The local synthetic demo prints
one successful and one unsuccessful remediation scenario without mutating
infrastructure.
