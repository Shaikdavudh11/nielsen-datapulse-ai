# Failure testing and engineering evaluation

Status: implemented as repeatable synthetic simulations. No live Kafka,
Kubernetes, storage, database, downstream service, AWS resource or remediation
side effect is executed by this feature.

## Scope

This feature generates a reproducible engineering evaluation across fifteen
failure and recovery scenarios:

- Kafka consumer stops
- consumer lag increases
- producer stops
- ETL processing fails
- schema changes
- duplicate records appear
- dataset becomes incomplete
- Kubernetes pod crashes
- CPU or memory exhaustion
- storage becomes unavailable
- database connection fails
- downstream service becomes unavailable
- resource consumption increases unexpectedly
- remediation fails
- pipeline recovers successfully

## Measurement model

The evaluator uses deterministic synthetic timestamps and existing local domain
logic:

- reliability rules measure detection outcomes
- root-cause correlation measures investigation and diagnosis output
- dependency graph impact analysis measures downstream impact accuracy
- remediation/recovery fields record synthetic success or failure expectations

The reported detection and investigation times are modeled scenario timings, not
wall-clock production SLO measurements. Reports disclose their simulation source
and must not be presented as live infrastructure results.

## Outputs

The `datapulse.failure_evaluation_demo` command exports JSON or Markdown reports.
Each scenario reports:

- detection time
- investigation time
- diagnosis accuracy
- downstream impact accuracy
- remediation success
- recovery verification
- false positives

## Acceptance tests

Unit tests assert the required scenario list, deterministic exports, simulation
disclosure, false-positive accounting, remediation failure and successful recovery.
