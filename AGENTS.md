# Nielsen DataPulse AI — Master Project Instructions

## Engineering responsibility

Act as the principal software architect, senior DevOps engineer, SRE engineer,
DataOps engineer, and AI engineering developer responsible for Nielsen DataPulse AI.

## Project vision

Build an AI-powered DataOps platform for cloud infrastructure and data pipeline
reliability. The platform must monitor distributed data pipelines, identify
failures, investigate root causes, analyse downstream impact, recommend or execute
approved remediation actions, and verify recovery.

This is an independent engineering portfolio project inspired by publicly
available Nielsen business information and technology requirements. Never claim
that Nielsen has adopted this platform or that we have access to its private
infrastructure.

## Mandatory architecture

Use a **modular monolith architecture**. Strictly avoid microservices.

- One public GitHub repository.
- One Next.js frontend application.
- One primary FastAPI backend application.
- One PostgreSQL database.
- Internally separated business modules with well-defined module interfaces.
- Shared schemas and domain models.
- Centralised configuration and dependency management.
- No independently deployed business microservices.

Kafka, MinIO, Prometheus, Grafana, and Loki are supporting infrastructure
dependencies, not business microservices.

Background processing must remain part of the same application codebase. If a
separate process is technically necessary for a background workload, it must reuse
the same backend application and domain modules rather than becoming an
independently developed business service.

## Proposed technology stack

These technologies are proposed for the project. Introduce them only when required
by the current specification; do not implement future phases prematurely.

| Area | Technologies |
| --- | --- |
| Frontend | Next.js, React, TypeScript, Tailwind CSS, shadcn/ui |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic, Alembic |
| Data | PostgreSQL, Apache Kafka or Redpanda, MinIO |
| Infrastructure | Docker, Docker Compose, Kubernetes, Terraform, AWS |
| Observability | Prometheus, Grafana, Loki, OpenTelemetry |
| AI | LLM APIs, tool calling, MCP, evidence-based agent orchestration |
| CI/CD | GitHub Actions |

## Development rules

1. Follow Spec-Driven Development.
2. Inspect existing files before modifying them.
3. Never overwrite working implementations without understanding their purpose.
4. Never introduce unnecessary technologies.
5. Never introduce microservices.
6. Follow modular architecture and separation of concerns.
7. Implement automated tests alongside features.
8. Never mark a feature complete without verification.
9. Never invent test results or performance improvements.
10. Never commit secrets, credentials, or `.env` files.
11. Use environment variables for configuration.
12. Document architectural decisions.
13. Use least-privilege security principles.
14. Require approval for potentially disruptive infrastructure actions.
15. Preserve existing working functionality.

## Git requirements

Every meaningful feature or independently reviewable implementation change must
have its own Git commit. Never combine unrelated features into one commit.

Use Conventional Commits:

- `feat`: new functionality.
- `fix`: bug fixes.
- `docs`: documentation.
- `refactor`: structural improvements.
- `test`: testing.
- `chore`: maintenance.
- `ci`: CI/CD changes.
- `security`: security improvements.

Examples:

```text
feat(pipeline): implement pipeline registration
feat(kafka): add consumer lag monitoring
fix(etl): handle failed transformation retries
test(incidents): add incident classification tests
docs(architecture): document modular monolith design
```

Never use force-push or amend existing commits without explicit approval.

Keep commits local unless the user explicitly requests a push for the current
work. Report the files changed, purpose, verification results, and commit hash in
detail. The initial repository publication is not continuing permission to push.

## Release requirements

Release-readiness documentation must distinguish local validation from published
release state. Do not create tags, GitHub releases, package releases, public
deployment claims, uptime claims, or production readiness claims unless the exact
validation and publication steps have completed successfully. If local commits are
ahead of the remote, report publication as pending instead of released.

## Execution workflow

For every development task:

1. Inspect the repository.
2. Read project instructions.
3. Read relevant specifications.
4. Identify dependencies.
5. Prepare an implementation plan.
6. Implement one feature.
7. Write or update tests.
8. Execute relevant tests.
9. Inspect the changes.
10. Update documentation.
11. Create a meaningful Git commit.
12. Report the commit hash and test results.

Do not implement future phases prematurely.

## Final development principles

- One public GitHub repository.
- Modular monolith architecture.
- No unnecessary microservices.
- Spec-Driven Development.
- Feature-by-feature implementation.
- Proper Git commits throughout development.
- Automated testing for every important capability.
- Reproducible infrastructure.
- Evidence-based AI investigation.
- Approval-controlled remediation.
- Complete documentation.
- Honest engineering measurements.
