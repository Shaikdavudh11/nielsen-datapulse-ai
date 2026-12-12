# Deterministic data reliability

The engine evaluates eight rules for the single synthetic audience pipeline.
Telemetry owns measurement/quality calculations; incidents owns correlation and
history. Both run in the existing backend. No LLM or new business service is used.
See [the specification](../../specs/features/008-data-reliability.md).

## Migrate and configure

Use the existing privileged migration/bootstrap procedure to upgrade to revision
0006, then deploy/restart the API and consumer from the same updated backend code.
Migration 0005 adds delivery evidence and `telemetry_receipts.stored_at`; 0006 adds
`incidents` and immutable `incident_events`. Bootstrap grants runtime SELECT/INSERT
on evidence tables, sequence usage for delivery IDs, and SELECT/INSERT/UPDATE on
incidents. Runtime does not receive DELETE, schema or trigger privileges.

For Compose, use the existing [local infrastructure guide](STREAMING_INFRASTRUCTURE.md).
For staged Kubernetes use the [operator guide](LOCAL_KUBERNETES.md): rebuild/import
the shared backend image, run bootstrap and then roll out application workloads.
Do not run destructive test fixtures against the application database. Reverting
these migrations removes the new history; back up and obtain approval before a
destructive application-database downgrade.

Set `DATAPULSE_DATABASE_URL` to the existing runtime connection. Configure object
storage as documented for [ETL](ETL_PROCESSING.md) to validate published datasets.
`DATAPULSE_KAFKA_GROUP` selects the monitored group; ingestion evidence belongs to
the fixed `datapulse.audience.v1` topic, not an arbitrary pipeline catalogue.

Optional policy overrides use a JSON environment variable; omitted fields retain
defaults. Invalid/unknown settings fail validation. Example:

```sh
export DATAPULSE_RELIABILITY='{"max_lag":100,"max_freshness_seconds":120,"window_seconds":300,"min_throughput":0.1,"min_completeness":1}'
```

Other settings are `max_schema_drift`, `max_duplicates`, `max_missing` (default 0),
`heartbeat_max_seconds` (30), `version` (1) and `enabled` (all eight rule names by
default). Thresholds are project demo choices. Limits compare strictly above a
maximum or below a minimum; equality is healthy. For example, to run lag only:

```sh
export DATAPULSE_RELIABILITY='{"enabled":["consumer_lag"],"max_lag":100}'
```

## Evaluate and inspect

From `apps/backend`, using its existing virtual environment:

```sh
.venv/bin/python -m datapulse.reliability_cli evaluate
.venv/bin/python -m datapulse.reliability_cli evaluate --job-id YOUR_JOB_UUID
.venv/bin/python -m datapulse.reliability_cli list --status open --limit 50
.venv/bin/python -m datapulse.reliability_cli history YOUR_INCIDENT_UUID
```

The evaluator collects a consistent PostgreSQL snapshot, finishes that transaction,
reads a completed dataset when selected, then atomically records eight results and
incident changes. JSON reports include classification, severity, measured value,
threshold, evidence availability, incident UUID and transition. Exit 0 means the
evaluation succeeded, including when it found incidents; dependency/configuration
failures exit nonzero with a redacted error. No mutation API is exposed before the
identity phase. These are trusted local operator commands; production mode refuses
execution. Results do not send external notifications or execute remediation.

Invoke `evaluate` periodically through your existing local scheduler to monitor
continuously. No scheduler is installed automatically. Evaluate each relevant job
explicitly: this phase does not discover or iterate a catalogue of pipelines/jobs.
The CLI list returns at most 100 newest episodes; history returns at most 100 newest
events for one episode. Full evidence remains in PostgreSQL.

## Evidence and incident interpretation

- Freshness uses first successful object-storage completion, not event-time or
  initial reservation. Replay cannot refresh it. Throughput counts unique stored
  receipts in `(observed_at - window, observed_at]`, divided by window seconds.
- New schema/duplicate/throughput rules require a full evidence window. Existing
  pre-migration receipt completion times are unknown and are not invented.
- Broker-coordinate replay does not add an observation; the same identity at a new
  coordinate is a duplicate, even if its first delivery predates the window.
  Coordinates assume the topic is not deleted/recreated with offsets reused.
- Schema drift means changed JSON fields/types or schema version. Malformed JSON
  and invalid business values are rejected separately. Stored evidence contains a
  digest and controlled metadata, never the raw rejected payload.
- A stale/unassigned/stopped consumer has unknown lag, not zero lag. An unavailable
  dataset is unknown; a digest/structural/count mismatch is zero completeness.
- Missing records require a terminal job and compare exact manifest identities to
  stored receipts. Completeness checks published counts and manifest/digest integrity.
- One open incident exists per rule/group, plus job ID for job-specific rules.
  Repeat breaches correlate. Healthy evidence records a `cleared` condition event;
  the incident remains open pending the future FR-13 verification workflow.
  Recurrence correlates into the same episode. Unknown/disabled results never
  imply recovery. Detection never executes or approves remediation.
- Every accepted evaluation retains its full policy and snapshot. Stale/equal-time
  evaluations are ignored; replay cannot replace newer evidence. A fixed local
  detector system actor records incident changes through the audit public interface
  in the same transaction; audit failure rolls everything back. Failed jobs remain
  failed snapshots; selecting a different job does not resolve the old job incident.

The append-only evidence/history currently has no automated retention policy. The
local design is bounded per evaluation but has not been load-tested for large
histories; indexes and query timeouts are in place. Retention, hosted auth, incident
UI, notifications, multi-pipeline scheduling, impact analysis and AI remain future
work. Adding them requires their own specifications.
