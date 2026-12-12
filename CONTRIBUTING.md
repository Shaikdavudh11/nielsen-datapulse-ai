# Contributing

Nielsen DataPulse AI uses spec-driven development in a modular monolith. Before
changing code, read `AGENTS.md`, the relevant feature specification under
`specs/features`, and the runbook under `docs/development`.

## Local Setup

Backend:

```bash
cd apps/backend
uv sync --dev
uv run ruff check .
uv run mypy src/datapulse
uv run pytest ../../tests/unit/backend ../../tests/unit/infrastructure
```

Frontend:

```bash
cd apps/frontend
npm ci
npm run format:check
npm run lint
npm run typecheck
npm test
```

Full local stack:

```bash
python3 scripts/local_stack.py init
python3 scripts/local_stack.py build
python3 scripts/local_stack.py up
python3 scripts/local_stack.py verify
```

## Workflow

- Keep features independently reviewable.
- Add or update tests with meaningful behavior changes.
- Keep business capabilities inside the backend/frontend modular monolith.
- Do not introduce business microservices.
- Do not commit `.env`, `.tfvars`, Terraform state, generated credentials,
  database dumps or local stack secrets.
- Use Conventional Commits.
- Do not push, tag, deploy or create releases without explicit approval.

## Validation Before Commit

Run the smallest focused check while developing, then run the relevant broader
suite before committing. For documentation-only changes, run the documentation
link check described in `docs/FINAL_PROJECT_REPORT.md`.
