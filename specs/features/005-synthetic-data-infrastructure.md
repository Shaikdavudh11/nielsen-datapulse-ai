# Synthetic streaming and object storage

Status: implemented and locally verified. See
[verification record](../../docs/testing/STREAMING_INFRASTRUCTURE.md).

This feature explicitly advances the Redpanda/MinIO portion of roadmap P8. This is
synthetic portfolio infrastructure, not Nielsen data or measurement methodology.
One backend codebase/image supplies the API, bootstrap CLI, generator and consumer.
The consumer is a process mode of that application, not a business microservice.

## Plan and contracts

1. Commit specification. Implement strict synthetic event contracts, deterministic
   seeded generation, Kafka producer/admin adapters and unit tests; commit.
2. Implement MinIO adapter, telemetry receipt persistence, consumer processing,
   retry/DLQ/health, migrations and tests; commit.
3. Add Compose, pinned images/source, least-privilege local bootstrap, real integration
   verification, start/stop/persistence checks and operating guide; commit locally.

Topics: `datapulse.audience.v1` and `datapulse.audience.dlq.v1`, three partitions,
replication factor one locally, delete retention seven days, max message 64 KiB.
Group: `datapulse-audience-v1`. Production replication/authentication requires a
separate deployment specification. Standard Kafka protocol via confluent-kafka;
no Redpanda-specific application SDK. Bootstrap creates absent topics and validates
existing configuration, never silently deletes/recreates a topic.

Input: UUID event_id; synthetic source/content IDs; play/pause/complete event type;
aware event_timestamp; literal schema_version=1 and synthetic=true. No personal
identifiers or arbitrary payload. Processing timestamp is assigned by the backend.
Generator: bounded count, explicit seed and UTC start; reproducible event IDs.
Size and schema validation precede processing. All code stays in the backend.

Receipts are owned by telemetry: unique (source_id,event_id), canonical payload
digest, server processing timestamp, pending/stored state and object key. Reserve
receipt in a short PostgreSQL transaction, upload outside the transaction, then
mark stored, then synchronously commit Kafka offset. Replay preserves processing
time and deterministic object content; conflicting same-ID payloads go to DLQ.
A pending receipt is resumable. No exactly-once claim across PostgreSQL/S3/Kafka.

MinIO stores processed JSON datasets under generated keys in one private bucket.
Runtime credentials have bucket-scoped get/put/list permissions and cannot create
users/buckets. Bootstrap has separate privileged credentials. S3 calls have bounded
connection/read timeouts and response bodies are closed. No arbitrary object URLs.

Permanent validation/conflict failures publish a bounded redacted DLQ envelope
(original topic/partition/offset, SHA-256, controlled reason, schema version), then
commit the input offset only after delivery acknowledgement. Never store raw invalid
input in DLQ. DLQ duplicates are possible after an acknowledgement/commit crash;
coordinates identify them. Retries are three bounded attempts with backoff. After
transient exhaustion stop without committing; restart replays the record. No
unbounded in-memory queues or automatic destructive replay command.

One consumer process per configured group is supported in this local foundation.
It persists heartbeat, status, assigned partitions, lag and processed/rejected counts
in PostgreSQL. Broker metadata/watermarks are checked periodically; stale heartbeat,
broker failure, no assignment or processing failure cannot claim healthy status.
A separate read-only API probe reports consumer health; existing app health remains
application-only. No automatic remediation or ingestion HTTP endpoints.

Compose: PostgreSQL, Redpanda, source-built MinIO, bootstrap/migration task, API and
consumer sharing one backend image; frontend remains runnable locally. Named volumes,
health checks, loopback-bound API/broker ports, private database/object storage ports.
Generated local credentials live in ignored .local files with mode 0600, never in Git
or printed. Start/stop never removes volumes. Destructive reset requires explicit
user action. Existing Docker workloads remain untouched.

Verification: unit tests for validation/generation/ack ordering/retries/failure paths;
real Redpanda delivery, consumer offsets, PostgreSQL dedupe, MinIO retrieval, DLQ,
consumer health, restart persistence, migration checks and existing regression tests.
Record exact results and limitations; do not claim tests skipped or blocked passed.

Sources: [Kafka Python](https://docs.confluent.io/kafka-clients/python/current/overview.html),
[Redpanda local setup](https://docs.redpanda.com/streaming/26.2/get-started/quick-start/),
[MinIO source](https://github.com/minio/minio) (AGPL-3.0, source revision pinned at build).
