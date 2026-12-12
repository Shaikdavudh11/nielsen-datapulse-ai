# Application foundation verification

Verified locally on 2026-12-12 for
[application foundation specification](../../specs/features/003-application-foundation.md), on macOS arm64
with Python 3.13.17 and the committed dependency lockfiles. These are local
functional checks, not production availability or performance measurements.

## Recorded results

| Check | Command / evidence | Result |
| --- | --- | --- |
| Backend tests | `.venv/bin/pytest` from `apps/backend`, using its configured root test directories | 28 passed |
| Python static checks | Ruff lint/format and strict mypy on backend source; Ruff on the OpenAPI export script | Passed |
| Frontend tests | `npm test` from `apps/frontend` | 33 passed across three test files |
| Frontend static checks | `npm run lint`, `npm run typecheck`, `npm run format:check` | Passed |
| Contract consistency | `npm run api:check` | Backend OpenAPI and generated TypeScript match |
| Production build | `npm run build` | Passed; overview, system status, not-found and icon routes generated |
| Browser integration | `npm run test:e2e` | 18 passed: nine scenarios on desktop and mobile Chromium |
| Local process startup | Uvicorn and `npm start`; real browser requests | Both started; versioned health returned HTTP 200 and the UI displayed Connected |
| Visual review | Connected overview at 1440 × 1000 and system status at 390 × 844 | Layout and health details reviewed |

Use [the development guide](../development/LOCAL_DEVELOPMENT.md) for installation,
complete commands, environment settings, and test port requirements. Backend
checks were run using the installed `.venv/bin` tools; `uv run` invokes those same
locked tools after `uv sync --frozen`.

## Coverage and limits

Backend tests exercise configuration rejection, redacted JSON logs, module import
boundaries, dependency overrides, lifecycle health, safe error envelopes, request
IDs, strict validation, OpenAPI, and allowed/rejected CORS origins.

Frontend tests exercise navigation, focus, state boundaries, response validation,
timeouts, cancellation, stale timestamps, polling visibility, outage recovery,
and clearing a prior healthy state. Browser tests use a real local backend and a
production frontend build. Outages and malformed payloads are injected by tests;
no external infrastructure is disrupted.

The normal connection/navigation browser cases produced no browser console errors
or page errors. Automated axe scans found no violations in the tested overview
and mobile navigation states. Keyboard focus and horizontal overflow checks also
passed. This does not establish complete accessibility compliance or coverage of
Firefox, WebKit, every viewport, or future business features.

No database, pipeline, broker, cloud resource, or LLM was exercised. Process
readiness must not be reported as their health. No uptime, throughput, latency
improvement, production readiness, or Nielsen infrastructure claims are made.
