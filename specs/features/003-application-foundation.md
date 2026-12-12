# Application Foundation

Status: implemented and locally verified. Scope is the frontend/backend foundation
required for the initial application foundation, a subset of roadmap P2. No business features are included.

## Decisions before implementation

- Use Next.js 16.5.1 App Router, React 19.3.1, TypeScript 5.9.3, Tailwind CSS 4.3.5,
  and owned shadcn/ui components generated with CLI 4.24.1. Use npm and one frontend lockfile.
  Registry versions were checked on 2026-12-12. Node 26.7.0 is installed locally.
- Use Python 3.13 (installed 3.13.17), FastAPI 0.168.0, Pydantic Settings 2.16.4,
  and Uvicorn 0.56.0, with uv and one backend lockfile. TestClient uses httpx2,
  the transport required by the resolved Starlette version.
- Backend package: `apps/backend/src/datapulse`, one application factory, `core`
  configuration/logging/errors, `api/v1` routing, and a health module. Do not create
  empty business-module implementations. Python tests live in the root test
  directories; frontend tests are colocated under the frontend workspace.
- There is no persistence requirement in this prompt. PostgreSQL, SQLAlchemy,
  Alembic, Docker, CI, identity, pipeline registration, agents, and remediation
  remain subsequent specified work. Do not report the entire roadmap P2 complete.
- Health reports application process/readiness only. No simulated database,
  pipeline, uptime, incident counts, or successful infrastructure checks.
- Browser health requests go directly to the configured FastAPI origin, exercising
  real CORS. No duplicate business backend or arbitrary proxy in Next.js.
- `NEXT_PUBLIC_API_BASE_URL` is a public build-time origin (default loopback port
  8000), never a credential. Invalid configuration fails validation. Backend
  settings use `DATAPULSE_` environment variables; no `.env` files are committed.
- Use a restrained neutral/teal dashboard, a persistent desktop sidebar, accessible
  mobile navigation, overview and system-status routes, truthful empty states,
  route loading/error boundaries, and a not-found page. Do not add fake charts or
  actions for unimplemented features.

## API contract

| Endpoint | Success | Failure / purpose |
| --- | --- | --- |
| `GET /health/live` | `{"status":"ok"}` | Process liveness; no external dependency checks. |
| `GET /health/ready` | `{"status":"ok"}` | 503 when startup has not completed or shutdown begins. |
| `GET /api/v1/health` | Typed status, service/version/environment, UTC checked time, and application-only check scope | Same readiness rule; strict query/header validation and documented errors. |
| `/docs`, `/redoc`, `/openapi.json` | Development documentation / machine schema | Disabled by default in production configuration. |

Every response carries `X-Request-ID` and health/error responses are not cached.
Accept an optional UUID request ID; generate a new ID if absent and return a
consistent validation error if malformed. Unknown query fields on the versioned
health endpoint are rejected, providing meaningful strict request validation
without adding a diagnostic echo or business endpoint.

All errors use `{"error":{"code":...,"message":...,"request_id":...,
"details":[{"field":...,"message":...}]}}`. Validation errors must not echo
submitted values, secrets, query strings, or exception details. Include 404, 405,
422, 503, and unexpected 500 responses. CORS must apply to error responses too.
Structured JSON logs include event, UTC time, method, route template, status,
duration, and request ID; never bodies, query strings, headers, or exception text.

Settings and health state use FastAPI dependencies. The lifespan manages readiness.
The application factory is testable without reading mutable global settings.
Allowed CORS origins are exact HTTP(S) origins; no wildcard, credentials, paths,
queries, or fragments. Production requires explicit HTTPS origins.

## Frontend integration contract

The API client has a five-second timeout, cancellation, response-shape validation,
typed errors, and request correlation. It exposes separate pending, healthy,
unavailable, and stale/error states; an earlier successful response never remains
green after a failed refresh. Poll every 30 seconds while the page is visible,
refresh on visibility return, cancel on unmount, and provide manual retry.
Service health does not imply pipeline health. UI timestamps identify the most
recent successful check or failed attempt.
Reject checked timestamps more than 60 seconds away from the browser clock;
this detects stale responses while requiring reasonably synchronised local clocks.

Generate frontend API types from the backend OpenAPI schema; add a reproducible
generation command and verify generated types during integration. Runtime checks
remain necessary because TypeScript types do not validate network responses.

## Verification and commit sequence

1. Commit this specification and scope clarification.
2. Backend feature: settings, lifecycle, health, exception/CORS/logging contracts,
   dependency overrides, OpenAPI, and pytest tests. Verify formatting, lint, type
   checks, tests, and a real Uvicorn startup/request before committing.
3. Frontend feature: App Router shell, responsive navigation and state boundaries,
   shadcn components, Vitest/Testing Library tests, production build and startup.
4. Integration feature: generated client contract, live health monitor, unit tests,
   Playwright desktop/mobile flows, real frontend-to-backend communication, blocked
   origin, unavailable/malformed responses, refresh/recovery, and accessibility.
   Browser tests build and start the production frontend, checking console errors
   during normal connection and navigation as well as desktop/mobile rendering.

Tests use no cloud resources or private data. Browser integration starts only local
processes; injected outage responses are test-controlled. Update setup and testing
documentation with actual commands/results. Review diffs and secrets before each
focused local commit. Do not push.

Actual commands, results, and test limits are recorded in
[application foundation verification](../../docs/testing/APPLICATION_FOUNDATION.md).

References: [system architecture](../architecture/SYSTEM_ARCHITECTURE.md),
[security architecture](../architecture/SECURITY_ARCHITECTURE.md),
[Next.js installation](https://nextjs.org/docs/app/getting-started/installation),
[shadcn/ui Next.js](https://ui.shadcn.com/docs/installation/next),
[FastAPI settings](https://fastapi.tiangolo.com/advanced/settings/), and
[FastAPI CORS](https://fastapi.tiangolo.com/tutorial/cors/).
