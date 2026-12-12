# Database foundation verification

The database and domain foundation was verified locally on 2026-12-12 using Python 3.13.17, PostgreSQL 17,
SQLAlchemy 2.0.59, Alembic 1.20.1 and psycopg 3.3.10. Dependencies are locked in
`apps/backend/uv.lock`. The test cluster used a private Unix socket, with no TCP
listener; no existing database was modified.

## Recorded results

- Full backend suite with explicit disposable-database configuration: **50 passed**.
- PostgreSQL cases: upgrade, downgrade/re-upgrade, metadata drift check, successful
  database probe, persisted audit reads, transaction rollback, UPDATE/DELETE/TRUNCATE
  protection, invalid-row rejection, and stale pooled connection recovery.
- Unit/API tests retain foundation coverage and add secret redaction, PostgreSQL
  driver/TLS configuration, bounded pool settings, safe database errors, audit
  validation/immutability/failure propagation, and module import boundaries.
- Without PostgreSQL opt-in, eight integration cases intentionally skip. This is
  disclosed by pytest and must not be counted as database verification.

## Scope

Only audit_logs and Alembic's revision table exist. All thirteen requested entity
shapes and all twelve requested capability boundaries are designed in
[the domain map](../../specs/architecture/DOMAIN_MODULES.md). Feature-specific
business tables and services remain gated there. This phase does not provide
user authentication, pipeline registration, AI, remediation, or FinOps execution.
There is one backend and one coordinated migration chain.

Tests use the database owner's privileges solely inside the disposable cluster
to migrate and terminate a test connection. Hosted role provisioning, encrypted
network connectivity, backup/restore, concurrency load and disaster recovery have
not been exercised. No production reliability or performance measurement is claimed.
