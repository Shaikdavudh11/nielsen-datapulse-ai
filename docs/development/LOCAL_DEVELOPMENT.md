# Local development

Prompt 03 establishes the application foundation from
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
[versioned health](http://127.0.0.1:8000/api/v1/health), and
[interactive OpenAPI documentation](http://127.0.0.1:8000/docs).
Stop the process with Ctrl+C. Readiness reflects lifecycle completion only;
PostgreSQL and pipeline checks have not been introduced.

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

Open [the workspace](http://127.0.0.1:3000). Overview and System status are real
routes. Other capabilities are labelled as planned, with no fabricated counts or
pipeline state. The sidebar becomes an accessible Sheet on smaller screens.
Loading, retryable route error, global error, and not-found states are included.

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
