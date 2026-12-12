# Architecture Documentation

Nielsen DataPulse AI is a modular monolith: one repository, one Next.js frontend,
one FastAPI backend, one PostgreSQL database and supporting infrastructure for
Kafka-compatible streaming, object storage and observability.

Core architecture documents:

- `specs/architecture/SYSTEM_ARCHITECTURE.md`
- `specs/architecture/MODULAR_MONOLITH.md`
- `specs/architecture/DOMAIN_MODULES.md`
- `specs/architecture/DATA_FLOW.md`
- `specs/architecture/SECURITY_ARCHITECTURE.md`
- `specs/architecture/TECH_STACK.md`

Supplemental architecture notes:

- `docs/architecture/COMPONENT_RESPONSIBILITIES.md`
- `docs/architecture/DATABASE_ARCHITECTURE.md`
- `docs/architecture/AI_AGENT_ARCHITECTURE.md`
- `docs/architecture/INFRASTRUCTURE_ARCHITECTURE.md`

Architecture decision records:

- `docs/decisions/ADR-0001-modular-monolith.md`
- `docs/decisions/ADR-0002-durable-dataset-publication.md`
- `docs/decisions/ADR-0003-local-kubernetes-observability.md`
