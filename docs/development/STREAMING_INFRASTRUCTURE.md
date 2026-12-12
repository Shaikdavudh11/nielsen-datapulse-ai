# Local synthetic data infrastructure

This stack generates fictional media/streaming events only. It is not a Nielsen
system or implementation of audience measurement. The API, producer CLI, consumer,
bootstrap and verification commands reuse one backend package and dependency lockfile.

## Start, generate, verify, stop

Prerequisites: Docker Engine/Desktop with Compose, Python 3 to run the wrapper,
Internet access for the initial image/source build, and free loopback ports 18000
(API) and 19092 (Kafka). PostgreSQL and MinIO have no host ports. Existing services
on port 3000 are unaffected. From the repository root:

```sh
python3 scripts/local_stack.py init
python3 scripts/local_stack.py build
python3 scripts/local_stack.py up
python3 scripts/local_stack.py status
python3 scripts/local_stack.py generate
python3 scripts/local_stack.py verify
python3 scripts/local_stack.py down
```

`init` generates random credentials in ignored `.local/compose.env` with mode 0600;
rerunning preserves existing credentials. Never publish this file or resolved
`docker compose config` output. `build` can take several minutes: MinIO is compiled
from its pinned official source. `up` waits for infrastructure, migrations and
bootstrap before starting the API and one consumer. `down` stops/removes only this
Compose project's containers/network; named PostgreSQL, Redpanda and MinIO volumes
remain. Do not use `down -v` or delete credentials to restart. A destructive reset
requires a separate explicit decision and removes data.

The API is at `http://127.0.0.1:18000`. `/health/database` checks schema/connectivity;
`/health/consumer` returns current group heartbeat, assignment count, lag and counters
when healthy, otherwise a safe 503. `/api/v1/health` remains application-only.
For the existing local frontend, set `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:18000`
before running/building it. Its current status panel does not display consumer lag.

Custom generation uses the same image and CLI:

```sh
docker compose --env-file .local/compose.env -f infrastructure/docker/compose.yaml exec api python -m datapulse.cli generate --count 100 --seed 7 --start 2026-01-01T00:00:00+00:00
```

Counts are bounded at 10,000; the same seed/start produces the same event identities.
`verify` publishes a new bounded fixture and tests real delivery, storage/retrieval,
replay, conflict and malformed-message DLQ, offset commits, health and limited object
permissions. It intentionally leaves its synthetic records in the persistent stores.
It is not a load benchmark and should run only on this local fixture stack.

The ETL processing feature extends `verify` through deterministic ETL and dataset publication.
See [ETL processing](ETL_PROCESSING.md) for manifest jobs, retry/recovery commands,
publication semantics and limits. Runtime grants now include job updates and
history SELECT/INSERT with sequence USAGE; history UPDATE/DELETE remain denied.

After a successful `verify`, `python3 scripts/verify_stack_lifecycle.py` can verify
persistence across a full Compose down/up. It compares PostgreSQL receipts, object
hashes, Kafka log ends and committed offsets, and leaves the stack running. It
operates only on this project and never removes volumes.

## Delivery and failure semantics

The input and DLQ topics each use three partitions, replication one, seven-day
retention and a 64-KiB message limit. The default group is `datapulse-audience-v1`.
`datapulse.cli topics` creates absent topics and rejects conflicting configuration;
it does not repair or recreate them silently. Application adapters use Kafka protocol
APIs rather than Redpanda-only business interfaces. Apache Kafka interoperability
is a design goal; the recorded runtime verification uses Redpanda.

Input fields: UUID event_id, synthetic source_id/content_id, play/pause/complete
kind, aware event_timestamp, schema_version=1 and synthetic=true. Processing assigns
processing_timestamp. Unknown fields, unsupported versions and non-synthetic IDs
are rejected. No raw invalid payloads are included in logs or the DLQ.

Processing reserves a receipt keyed by (source_id,event_id), uploads a canonical
processed JSON artifact outside the transaction, marks the receipt stored, then
commits the Kafka offset synchronously. A retry uses the original timestamp/key;
a different payload under the same ID is quarantined. A crash after upload but
before marking/committing leaves replayable work, not an exactly-once guarantee.
Receipts are metadata, not a second copy of the processed dataset. There is no
cross-store transaction. Pending receipts can remain when retries exhaust.

Malformed/conflicting messages go to `datapulse.audience.dlq.v1` with topic,
partition, offset, SHA-256 and a controlled reason. DLQ delivery must be acknowledged
before committing the source offset. A crash between these steps can duplicate a
DLQ record; deduplicate by source coordinates. Raw poison payload replay is not
provided. Correct source data and deliberately produce a new valid synthetic event.

Transient processing/DLQ failures get three attempts with 0.25/0.5-second backoff;
then the process exits without committing that input. Compose restarts it, so a
persistent outage can produce repeated bounded retry cycles. Kafka retains the
record only within its retention window: seven days is not indefinite durability.
Inspect dependency health before intervening. Never reset group offsets as a
substitute for recovery. Counters reflect the current consumer process lifetime.

One consumer process per configured group is supported in this foundation. Do not
scale the Compose consumer yet: the group heartbeat row represents one process.
Polling validates broker metadata/watermarks every five seconds; heartbeat age over
30 seconds, no assignments, unknown lag, processing failure or broker failure cannot
report healthy. Rebalancing can temporarily report unavailable. A large positive
lag is visible but has no alert threshold yet. Graceful shutdown closes the consumer
without auto-committing and marks its heartbeat stopped.

## Permissions, persistence and deployment limits

Bootstrap alone receives PostgreSQL owner and MinIO root credentials. Runtime
PostgreSQL credentials cannot create tables and have only required table grants;
audit grants exclude UPDATE/DELETE. Runtime MinIO credentials can list the private
bucket and get/put only the `processed/` prefix; they cannot create buckets/users.
Root credentials do not enter API or consumer environments. Local plaintext Kafka
is loopback/private-network only; hosted SASL/TLS, broker ACLs, replication and
resource sizing need their own specification. Settings reject enabling these local
streaming adapters under production configuration.

MinIO's official repository is source-based and archived. This project pins its
source revision and retains its AGPL-3.0 license in the image; this does not select
a license for this repository. No claim of vendor maintenance or production
suitability is made. See [official MinIO source](https://github.com/minio/minio).

For diagnostics, use `status`, the health endpoints, and targeted Compose logs.
Application failures log controlled event names; avoid printing environment values.
Persistent volume backups, retention cleanup, multi-consumer monitoring, hosted
security and production disaster recovery are outside this local demonstration.
