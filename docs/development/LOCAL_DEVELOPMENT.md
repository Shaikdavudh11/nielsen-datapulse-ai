# Local development

The application foundation establishes the scope from
[the feature specification](../../specs/features/003-application-foundation.md).
This is an independent portfolio project with no Nielsen system access. Keep Git
commits local; push only when explicitly requested.

## Backend

Prerequisites: uv and Python 3.13. The repository records the Python minor version;
`uv.lock` fixes the resolved dependencies. From the repository root:

```sh
cd apps/backend
uv sync --frozen
uv run uvicorn datapulse.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Use `--reload` for local editing if desired. Disable Uvicorn's standard access log
as shown: the application emits JSON access events with route templates, request
IDs and latency, without bodies, headers, query strings, or exception messages.
Uvicorn's own startup/shutdown messages are separate server diagnostics.

Check [liveness](http://127.0.0.1:8000/health/live),
[readiness](http://127.0.0.1:8000/health/ready),
[versioned health](http://127.0.0.1:8000/api/v1/health),
[Swagger UI](http://127.0.0.1:8000/docs),
[ReDoc](http://127.0.0.1:8000/redoc), and the
[OpenAPI JSON schema](http://127.0.0.1:8000/openapi.json).
Stop the process with Ctrl+C. API routes enforce a strict `default-src 'none'`
CSP, while `/docs` and `/redoc` allow Swagger UI and ReDoc assets when
`DATAPULSE_DOCS_ENABLED` is enabled (the default outside production).

### Backend configuration

Set environment variables in the launching shell. No `.env` file is required,
implicitly loaded, or committed. JSON arrays are used for CORS origins.

| Variable | Default | Validation / meaning |
| --- | --- | --- |
| `DATAPULSE_ENVIRONMENT` | `development` | `development`, `test`, or `production`. |
| `DATAPULSE_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, or `ERROR`. |
| `DATAPULSE_CORS_ORIGINS` | `["http://localhost:3000","http://127.0.0.1:3000"]` | Exact HTTP(S) origins without paths, credentials, wildcard, query, or fragment; production requires HTTPS. |
| `DATAPULSE_DOCS_ENABLED` | Enabled outside production | Explicit boolean override for `/docs`, `/redoc`, and `/openapi.json`. |

Example for a different local frontend port:

```sh
export DATAPULSE_CORS_ORIGINS='["http://127.0.0.1:3100"]'
```

CORS only controls browser access; it is not authentication. The current endpoints
expose application health and no business data. Identity and resource permissions
must be implemented before hosted business features. Do not treat this local
foundation as a production deployment.

### Backend checks

From `apps/backend`, after dependency installation:

```sh
uv run ruff check src ../../tests/unit/backend ../../tests/integration/backend
uv run ruff format --check src ../../tests/unit/backend ../../tests/integration/backend
uv run mypy src
uv run pytest
```

Tests cover settings, JSON logging, package import direction, lifecycle readiness,
strict requests, correlated safe errors, OpenAPI, CORS preflight and unexpected
error responses. Test-only routes are registered only in test application instances.
No database, broker, cloud resource, or LLM is needed.

## Frontend

Use Node.js >= 22.14 (the local runtime recorded in `.node-version` is 26.7.0)
and npm. TypeScript is pinned to 5.9.3 to satisfy the installed Next.js ESLint
configuration and OpenAPI generator's peer requirements.

From the repository root, in a separate terminal:

```sh
cd apps/frontend
npm ci
npm run dev
```

Open [the workspace](http://127.0.0.1:3000). The sidebar becomes an accessible Sheet
on smaller screens, and loading, retryable route error, global error, and
not-found states are included.

For faster initial page loads without Next.js dev-server on-demand compilation,
build and serve the production bundle instead:

```sh
cd apps/frontend
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000 npm run build
npm start -- --port 3000
```

To verify and serve the production build from `apps/frontend`:

```sh
npm run lint
npm run typecheck
npm test
npm run format:check
npm run build
npm start
```

Run either the development server or production server on port 3000, not both.
Stop with Ctrl+C. No external fonts or image requests are required for rendering.
The vendored shadcn/ui source notice is preserved in
[THIRD_PARTY_NOTICES.md](../../apps/frontend/THIRD_PARTY_NOTICES.md); it does not
change the repository's pending license decision.

## Frontend/backend integration

The browser calls FastAPI directly. `NEXT_PUBLIC_API_BASE_URL` defaults to
`http://127.0.0.1:8000`; set it to an HTTP(S) origin without a path, credentials,
query, or fragment. It is public and embedded at build time. Restart `npm run dev`
after changing it, or rebuild before `npm start`. Do not put secrets in it.

The browser's exact frontend origin must appear in `DATAPULSE_CORS_ORIGINS`.
`localhost` and `127.0.0.1` are different origins. HTTPS frontends require an HTTPS
API to avoid mixed-content blocking; hosted deployment is future work.

Health requests have a five-second timeout and a UUID correlation header. The
monitor checks every 30 seconds while visible, refreshes when the tab returns,
cancels work on unmount, and offers manual retry. Responses are validated at
runtime. A timestamp over 60 seconds away from the browser clock is rejected as
stale; check both clocks if this happens. Failed refreshes remove the previous
healthy state. A healthy application does not establish database or pipeline
health.

### API contract

FastAPI owns the contract. After backend dependencies are installed, run from
`apps/frontend`:

```sh
npm run api:generate
npm run api:check
```

Generation exports a deterministic OpenAPI document without starting a server,
then generates TypeScript declarations. Commit both generated files with contract
changes. `api:check` fails on backend/schema or schema/type drift and does not
rewrite them. The runtime client still validates untrusted responses.

### Browser integration tests

After both applications' dependencies are installed, run from `apps/frontend`:

```sh
npm exec playwright install chromium
npm run test:e2e
```

On Linux, Playwright may also need operating-system browser dependencies; consult
its installation output. Tests build and start the production frontend on port
3100 and Uvicorn on port 8001 with an explicit test-only CORS origin. Both ports
must be free. Playwright stops its processes when finished. The test build embeds
API port 8001: run `npm run build` again before using `npm start` with the normal
port 8000 API. Do not run concurrent builds in this frontend workspace.

The suite covers desktop and mobile Chromium, live CORS requests, request IDs,
navigation, loading, API outages and retry, failed refreshes, malformed responses,
rejected origins, not-found navigation, keyboard focus, automated axe checks, and
horizontal overflow. Browser errors fail the normal connection/navigation cases.
This does not certify all accessibility requirements or other browser engines.

Python tests live in `tests/unit/backend` and `tests/integration/backend`.
Frontend unit/component tests are colocated in `apps/frontend/src`; browser tests
live in `apps/frontend/e2e`, using the frontend's one dependency manifest. No
separate test application or business service is created. Failure traces and
screenshots go to ignored `apps/frontend/test-results`; inspect them locally and
do not publish any future traces containing sensitive data.

## PostgreSQL Foundation

Use PostgreSQL 17 for local verification. Set `DATAPULSE_DATABASE_URL` in the shell
using the `postgresql+psycopg://` scheme, database name, host and runtime credentials.
Do not commit the URL or print it in diagnostics. Production requires
`sslmode=verify-full` and trusted CA configuration. Run migrations with a separate
DDL-capable account; the runtime account must not own schemas or be a superuser.

From `apps/backend`, after `uv sync --frozen`, run `uv run alembic upgrade head`
using migration credentials, then start the existing Uvicorn command with runtime
credentials. Migrations never run automatically on startup. Review backups and
migration reversibility before applying to persistent databases. Downgrades may
remove feature data and require explicit approval outside disposable tests.

`GET /health/database` returns 200 only when configured, reachable, and at the
application's expected migration revision; otherwise it returns a safe 503.
Existing application health endpoints retain their original meaning. The pool has
five connections by default, no overflow, three-second acquisition/connect limits,
five-second statement and two-second lock limits, and stale-connection pre-ping.
`DATAPULSE_DATABASE_POOL_SIZE` accepts 1–20 and `DATAPULSE_DATABASE_POOL_TIMEOUT`
accepts 1–30 seconds. Transactions commit on success and roll back on exceptions;
failed transactions are not automatically replayed. Shutdown disposes the pool.

The existing UI does not consume the separate database probe yet. A green
application indicator must not be read as database readiness.

### PostgreSQL integration tests and audit ownership

Provision a disposable PostgreSQL database whose name starts with `datapulse_test_`.
Set `DATAPULSE_TEST_DATABASE_URL` to its psycopg URL and explicitly set
`DATAPULSE_ALLOW_TEST_RESET=1`, then run `uv run pytest` from `apps/backend`.
These tests downgrade to base and recreate the schema, deleting test data. They
refuse other database names. Without the test URL, eight PostgreSQL tests skip;
a passing unit-only run is not database verification. Never point them at a
persistent development, shared, or production database.

`datapulse.modules.audit.public` exposes immutable `AuditCreate`/`AuditEvent` DTOs
and `AuditService`/`AuditStore`. At the composition/workflow boundary, create an
`AuditRepository(session)` and pass it into `AuditService`. Wrap related operations
in `Database.transaction()`; services flush but do not commit. Audit failure must
abort the workflow. Services use typed records, not cross-module ORM instances.

The current table stores identifiers and action keys only, not arbitrary payloads
or secrets. PostgreSQL rejects UPDATE, DELETE and TRUNCATE through a trigger.
There are no public audit routes yet: identity and authorised queries are later
features. Runtime roles need SELECT/INSERT on `audit_logs` and SELECT on
`alembic_version`; DDL ownership belongs to the migration role. PostgreSQL owners
can disable triggers, so this is append-only application storage, not tamper-proof
forensics. Read `specs/architecture/DOMAIN_MODULES.md` for deferred entity gates.

## Synthetic Streaming Stack

See [the streaming infrastructure guide](STREAMING_INFRASTRUCTURE.md) for the
Compose-based PostgreSQL/Redpanda/MinIO setup, event generation, same-backend consumer,
DLQ semantics, API health and persistent-volume lifecycle. The original local
frontend/backend workflow remains available without these infrastructure services.

## Standalone Frontend Image

The frontend now builds Next.js standalone output. From the repository root:

```sh
docker build -t nielsen-datapulse-frontend:p07 -f infrastructure/docker/Frontend.Dockerfile .
```

The image runs as the non-root Node user on port 3000 and includes the traced
server plus static assets. Node 24 is pinned by digest; `npm ci` uses the existing
lockfile. The build disables telemetry and bounds its Node heap to 1 GiB. The
browser API origin defaults to `http://127.0.0.1:18000` through a build argument;
changing it requires a rebuild and matching backend CORS configuration. Runtime
environment variables cannot rewrite already-built public browser configuration.

Verification: container production build passed; frontend lint, type checks,
33 tests and the generated API-contract check passed. Kubernetes startup/readiness
also passed for this image. No visual layout or browser interaction changed.
