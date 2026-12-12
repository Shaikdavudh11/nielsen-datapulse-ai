# ADR-0002: Durable dataset jobs and database-authoritative publication

Status: accepted for ETL processing. The decision was specified before implementation in
[ETL processing feature](../../specs/features/006-etl-processing.md).

The streaming foundation already stores validated, deduplicated synthetic events.
Dataset aggregation needs recoverable execution without another business service
or an unsafe claim of atomic writes across PostgreSQL and object storage.

Keep processing inside telemetry, its existing domain owner. Persist an explicit
bounded manifest, guarded job state, expiring claim token and append-only history
in the existing PostgreSQL database. Use row locks only for short transitions;
perform object I/O outside transactions. Reuse the backend image for operator CLI
execution. Defer a scheduler until its own feature requires one.

Derive deterministic dataset bytes and a content-addressed object key. Upload first,
then commit the Completed state and object reference. PostgreSQL is the publication
authority. This permits safe replay after an ambiguous upload/commit, but can leave
orphan objects. Cleanup and a general catalog registry remain separate work.

In-memory jobs would lose history and retries on restart. Distributed transactions
across PostgreSQL and MinIO are unnecessary and unsupported here. A new worker
business microservice would violate the selected modular monolith and add deployment
and interface complexity. An execution process, when required later, must reuse
this backend's modules and contracts.

Consequences: bounded 100-event snapshots, three attempts with durable retry timing,
fenced 120-second claims, deterministic validation failures, explicit operator
recovery and controlled failure codes. Terminal retries require a new job identity.
This implements ETL reliability for the local synthetic demonstration, not a
production workload scheduler or an exactly-once processing guarantee.
