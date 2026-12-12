# Deterministic reliability intelligence

The data reliability feature extends the synthetic audience pipeline inside the existing monolith.
This is our engineering design, not a claim about Nielsen systems. No LLM is used.

## Scope and implementation order

1. Pure telemetry-owned rules and validated configuration, with boundary tests.
2. Durable ingestion evidence and telemetry-owned snapshot collection; migration
   and real PostgreSQL tests, preserving existing ingestion/ETL contracts.
3. Incidents module with atomic correlation, evidence and evaluation history;
   backend CLI composition, simulated failure demonstration and documentation.

Dependencies: existing Kafka coordinates/validation, receipt identities, consumer
heartbeats, ETL manifests/history, published object digests and PostgreSQL. No new
runtime dependency, business service, frontend screen or unauthenticated mutation
API. Operator CLI uses existing runtime database/object credentials. Continuous
invocation can be scheduled externally; no new scheduler deployment is required.

## Rules (version 1)

Evaluate an explicit UTC observation time and bounded window (default 300 seconds).
Thresholds and enabled rules are validated from a JSON configuration environment
variable. Defaults are project demo policy, not Nielsen targets. Comparisons are
strict: values equal to a maximum/minimum are healthy. Each result is healthy,
breached, unknown or disabled and includes the measurement and applied threshold.

| Classification | Measurement | Default breach | Severity |
| --- | --- | --- | --- |
| consumer_lag | Fresh, running, assigned consumer committed-offset lag | > 1000 records | warning |
| pipeline_freshness | Age of latest stored unique receipt | > 300 seconds | warning |
| etl_failure | Failed state of the explicitly selected job | failed | critical |
| schema_drift | Schema-incompatible JSON objects at distinct broker coordinates in window | > 0 | critical |
| duplicate_records | Valid deliveries with an identity previously delivered at another coordinate | > 0 | warning |
| missing_records | Manifest identities lacking stored receipts | > 0 | critical |
| processing_throughput | Unique stored receipts in window / window seconds | < 0.01 records/s | warning |
| dataset_completeness | Validated published actual / expected record count | < 1.0 | critical |

A manifest job is optional. Job/dataset rules are unknown without the corresponding
job/evidence. Missing records are evaluated only for terminal jobs, so pending
input does not prematurely trigger an incident. Completeness requires a completed
job, an accessible digest-verified dataset, exact manifest identity agreement,
consistent aggregation/counts and positive expected count; inconsistent dataset
structure yields completeness 0, unavailable objects yield unknown. Missing and
completeness are separate evidence: input availability vs published output quality.

Consumer evidence older than 30 seconds, negative/future timestamps, unavailable
collection and insufficient throughput/schema/duplicate observation coverage yield
unknown. Unknown/disabled results never resolve an existing incident. Freshness
measures ingestion processing time, not a source's event-time watermark. Throughput
uses durable unique receipts, not resettable process counters. Unsupported schema
versions, missing/extra fields and incompatible field types are drift; malformed
JSON and business-value validation failures remain rejected messages, not drift.

Ingestion evidence stores broker coordinates, controlled outcome, source/event
identity for valid events, payload SHA-256 and observation time; never raw payload.
A unique coordinate constraint makes consumer replay idempotent. Reused coordinates
with different payloads fail closed. Evidence is written before committing Kafka
offsets. Duplicate replay at the same coordinate is not a new duplicate record;
repeat identity at another coordinate is. Historical evidence before migration
cannot be reconstructed; new-window rules warm up for a full window.

## Incident semantics and boundaries

Telemetry owns evidence, snapshot collection and pure rules. Incidents consumes
only telemetry's public contracts. CLI composes them; modules do not import each
other's ORM/repositories. Incidents own episodes and append-only evaluation events.
Fingerprint = fixed synthetic pipeline + consumer group + rule + optional job ID
(job-specific rules only). One active episode per fingerprint; concurrent repeats
correlate. Healthy evidence records a condition-cleared event but leaves the
incident open. Recurrence correlates into that episode until the later FR-13
verification workflow authorises resolution. Detection cannot bypass the lifecycle
in the functional requirements.

Persist the full rule configuration, evidence and observation time with each
accepted evaluation. Required incident mutations include an atomic audit record
from the fixed local detector system actor through audit's public interface.
Reject stale/equal-time evaluations per fingerprint, serialize
concurrent writes, and atomically commit episode changes plus event history.
Unavailable evidence never implies recovery. No automatic remediation, downstream
impact, acknowledgement workflow, identity system or AI is introduced here.

## Acceptance and verification

Unit tests cover all eight detections, exact boundaries, custom/disabled thresholds,
unknown/stale evidence and schema classification. PostgreSQL tests cover migration
round-trip, coordinate replay, cross-window duplicates, snapshot measurements,
durable incidents, concurrent correlation, stale replay, condition clearing/recurrence and
rollback. A deterministic synthetic scenario demonstrates each classification and
healthy condition clearing through the real persistence workflow. Existing backend tests,
static typing, module boundaries and secret scanning must pass. Report actual
results; keep all commits local and do not start resource-heavy Kubernetes workloads
for database-only verification.

First implementation checkpoint: all eight pure rules and central
`DATAPULSE_RELIABILITY` JSON policy validation are implemented. The 23 focused unit
tests, Ruff and strict mypy passed. Persistence and live-source collection follow.

Second checkpoint: migration 0005 adds append-only redacted delivery evidence and
nullable first-storage completion timestamps. Existing receipts are not backfilled
with invented completion times. Storage replay preserves the original completion
time. Collector uses a repeatable-read database snapshot and closes its transaction
before reading a published object. The full backend suite passed 139 tests against
disposable PostgreSQL, including migration round-trip and unavailable/corrupt object
cases; Ruff and strict mypy passed. An intermediate test schema from the unfinished
migration needed reconciliation before the successful clean migration run.

Third checkpoint: migration 0006, incident episodes/evaluation events and the local
operator CLI are implemented. All 163 backend tests passed with disposable
PostgreSQL. This includes eight persisted classifications, duplicate/stale replay,
concurrent correlation, unknown/disabled behavior, condition clearing/recurrence, rollback,
append-only enforcement and CLI collection/list/history. A test module naming
collision was corrected before the successful run. See the
[operator guide](../../docs/development/DATA_RELIABILITY.md) for migration and use.

Final requirements reconciliation: FR-07/FR-13 prohibit detector-only incident
resolution. The initial implementation's automatic resolution was identified in
review and is superseded by condition-cleared evidence with incidents still open.
FR-14 requires atomic audit through the audit module; this is part of the incident
workflow, not a new identity or remediation implementation.

Final acceptance: 165 backend tests passed with real disposable PostgreSQL and no
skips. The synthetic ingestion/ETL-to-incident demonstration persisted all eight
classifications, ignored repeat evaluation and recorded healthy condition clearing
without incident resolution. Ruff/format, strict mypy, migration metadata/round-trip
and module boundaries passed. Detailed scope and corrections are recorded in the
[verification report](../../docs/testing/DATA_RELIABILITY.md).
