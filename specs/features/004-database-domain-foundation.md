# Database and domain foundation

Status: implemented and verified for the scoped foundation. See
[verification](../../docs/testing/DATABASE_FOUNDATION.md).

Scope: Database and domain foundation. One PostgreSQL database, synchronous SQLAlchemy 2.x with psycopg
3, one Alembic history, explicit transaction ownership, and tested module boundaries.
No business microservices. Existing application health remains application-only.

## Implementation order

1. Commit this specification and domain ownership design.
2. Add validated optional database configuration, bounded connection pool,
   transaction context, migration baseline, and a separate database probe. Preserve
   the database-free frontend foundation. Production database settings require TLS.
3. Implement audit append/read as the first persistent domain capability, with
   immutable records, validation, repository and service interfaces, and a migration.
4. Verify migrations and transactions against disposable PostgreSQL, enforce import
   boundaries, update setup/results, and commit each capability locally.

Database configuration is optional for the existing shell. `/health/database`
returns 503 when absent/unreachable/unmigrated; liveness and the existing versioned
application contract remain unchanged. Connection checkout uses pre-ping, bounded
pool/wait/connect/statement timeouts. Broken transactions are rolled back, never
blindly retried. Shutdown disposes connections. No startup DDL or automatic migration.
Sync database work runs in FastAPI's thread pool, not in async route bodies.

Only `audit_logs` is needed by the initial append/read capability. All other
requested entities are designed in the domain map and introduced with their
features. No unauthenticated business mutation endpoints, password/session system,
LLM execution, or synthetic placeholder services are introduced. Audit is internal
until identity and authorised queries exist. Audit mutation protection is enforced
in PostgreSQL as well as by the repository interface; an administrator can still
alter the database, so this is not tamper-proof storage.

Acceptance: migrations upgrade/downgrade/re-upgrade; metadata matches migrations;
commit/rollback and constraint behaviour on PostgreSQL; stale connection recovery;
database probe failure handling; safe secret configuration; ownership import checks;
existing tests pass. Integration tests must explicitly select a disposable database
and must refuse arbitrary database names. No push.

References: [pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html),
[Alembic](https://alembic.sqlalchemy.org/en/latest/tutorial.html), and
[domain map](../architecture/DOMAIN_MODULES.md).
