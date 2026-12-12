# Product requirements

Status: product and architecture planning baseline; no application capability is implemented by this document.
Source review date: 2026-12-12.

## Source basis and limits

The complete available brief is the master project instructions supplied in the
conversation and [AGENTS.md](../../AGENTS.md), together with the
[foundation specification](001-project-foundation.md). No separate project-knowledge
attachment was available in the repository or connected resources during this
review. Reconcile any later-supplied brief before implementing affected features.
This limitation must not be represented as having read an unavailable document.

Nielsen DataPulse AI is an independent engineering portfolio project. It is not
affiliated with, endorsed by, or adopted by Nielsen. We have no access to Nielsen's
private infrastructure, production data, operational procedures, or internal SLAs.

## Evidence register

The following categories apply throughout the specification set. Sources support
only the narrow statements in this table; they do not establish an implementation
blueprint. Public postings may change or disappear, and their current hiring status
is not established here. Summaries are paraphrases, not copied job descriptions.

| ID | Category | Supported statement and source | Limit |
| --- | --- | --- | --- |
| R-01 | Verified public Nielsen research | Nielsen describes its business as audience measurement, data, and analytics across media channels. [About Nielsen](https://www.nielsen.com/about-us/about/) | Business context, not a software architecture. |
| R-02 | Verified public Nielsen research | Its Big Data + Panel description combines device-derived television data with people-based panels. [Big Data + Panel](https://www.nielsen.com/data-center/big-data-panel/) | A published measurement approach; no inference about internal topics, schemas, or services. |
| R-03 | Verified public Nielsen research | Nielsen's About page identifies confidentiality, integrity, and availability as trust priorities. [About Nielsen](https://www.nielsen.com/about-us/about/) | Does not establish this project's compliance or Nielsen's specific controls. |
| J-01 | Public job-description technology signal | A Nielsen-listed Director, MTS (DevOps) role for Gracenote India mentions AWS, EKS, MSK, Terraform, Python, Grafana, Loki, Prometheus, OpenTelemetry, and operational reliability. [Public LinkedIn posting](https://in.linkedin.com/jobs/view/director-mts-devops-at-nielsen-4452253802) | Role-specific public description, not an independently verified inventory or proof of company-wide adoption. |
| A-01 | Project engineering assumption | A synthetic pipeline reliability demonstrator is a useful portfolio scope. | A project choice, not a Nielsen requirement. |
| A-02 | Project engineering assumption | One organisation and one environment per deployment, with a small operator group. | Multi-tenant SaaS and multi-region operation are outside the initial scope. |
| A-03 | Project engineering assumption | Use the mandated modular monolith and the staged stack in [TECH_STACK.md](../architecture/TECH_STACK.md). | Next.js, FastAPI, PostgreSQL, MinIO, GitHub Actions, and this AI design are our choices. |
| A-04 | Project engineering assumption | Numeric targets in [NON_FUNCTIONAL_REQUIREMENTS.md](NON_FUNCTIONAL_REQUIREMENTS.md) are proposed acceptance targets. | Neither Nielsen SLAs nor measured results. |
| A-05 | Project engineering assumption | Synthetic metadata and logs are sufficient for development and demonstration. | No real audience, household, personal, client, or proprietary datasets. |

Do not turn J-01 into a claim that Nielsen uses this topology, these module
boundaries, or this remediation model. Its mention of microservices does not alter
our explicit modular-monolith requirement. Technologies appearing only in a job
description are not automatically dependencies of this project.

## Purpose and problem

Provide a single operational workflow for understanding a pipeline failure: what
failed, what evidence supports the diagnosis, which outputs may be affected, what
action is permitted, and whether recovery actually occurred. The working problem
is fragmented telemetry and manual correlation in a representative synthetic
DataOps environment, not an assertion about Nielsen's current operations.

## Target users

| Persona | Primary task | Product outcome |
| --- | --- | --- |
| Data engineer | Register pipelines, examine run and quality failures | Trace a failed stage to evidence and affected outputs. |
| SRE / DevOps engineer | Investigate infrastructure symptoms and recovery | Correlate workload health with pipeline incidents. |
| DataOps operator | Triage incidents and coordinate approved retries | Follow an auditable incident timeline. |
| Authorised approver | Evaluate a concrete remediation proposal | Understand scope, preconditions, risk, rollback, and verification before approving. |
| Read-only stakeholder | Check freshness and potential downstream impact | See observed facts and uncertainty without write access. |
| Platform maintainer | Manage access, configuration, and deployment | Operate a reproducible, bounded system. |

Personas are design hypotheses. No Nielsen users have been interviewed or claimed
as customers. Permissions are defined separately from job titles in
[SECURITY_ARCHITECTURE.md](../architecture/SECURITY_ARCHITECTURE.md).

## Product scope and priorities

The first complete demonstrator must register a dependency graph, run a synthetic
pipeline, ingest evidence, detect an incident, estimate impact, generate an
evidence-backed investigation, obtain explicit approval, execute an allowlisted
action in the demo environment, and independently verify recovery.

| Priority | Capability | Requirement mapping |
| --- | --- | --- |
| Must | Access control, audit trail, pipeline registry and dependency graph | FR-01, FR-02, FR-03, FR-14 |
| Must | Synthetic runs, ingestion, health/freshness/quality evaluation | FR-04, FR-05, FR-06 |
| Must | Incidents, deterministic impact assessment and operator views | FR-07, FR-08, FR-15 |
| Must | Evidence-backed AI assistance with useful non-AI fallback | FR-09 |
| Must | Proposals, approvals, constrained execution, recovery checks | FR-10, FR-11, FR-12, FR-13 |
| Later | Streaming, object evidence storage, and read-only infrastructure adapters | FR-16, FR-17 |
| Later | Reproducible deployment and tested restore procedures | FR-18 |

Requirement definitions and acceptance examples are in
[FUNCTIONAL_REQUIREMENTS.md](FUNCTIONAL_REQUIREMENTS.md). “Later” means a dependency
gated phase, not permission to implement it during the specification baseline.

## Boundaries and non-goals

- Build one frontend, one primary backend, and one PostgreSQL database per environment.
- Observe distributed pipelines without splitting our business logic into services.
- Model synthetic ingestion, validation, transformation, and published aggregates;
  do not reproduce Nielsen measurement algorithms or claim equivalent accuracy.
- Do not build a general ETL scheduler, data warehouse, arbitrary shell executor,
  autonomous infrastructure administrator, billing platform, or multi-tenant SaaS.
- No unapproved mutations, destructive remediation, production fault injection,
  outbound email/chat integration, or third-party data collection in the baseline.
- No claims of regulatory certification, production readiness, availability, or
  performance improvement without separately recorded evidence.

## End-to-end acceptance journey

1. An operator registers a synthetic pipeline, its stages, owner, and downstream
   dataset dependencies, with a versioned health policy.
2. A controlled scenario causes a run failure. Telemetry includes source and receive
   times, run/stage identity, and correlation metadata.
3. A deterministic rule opens one correlated incident. The dashboard shows its
   evidence and the graph version used for potential impact.
4. An investigation distinguishes observations, hypotheses, contradictory evidence,
   and missing data. LLM failure leaves the evidence and rule results available.
5. An operator requests a typed remediation proposal. A separate approver reviews
   the exact target and parameters. Expired or changed proposals cannot execute.
6. Execution records an attempt and outcome. A successful command alone never
   closes the incident; fresh health, quality, and freshness checks must pass.
7. The timeline explains the diagnosis, decision, action, and recovery or escalation.

## Success measures and release gate

Measure detection latency, investigation completion/abstention, evidence citation
validity, duplicate-incident rate, blocked unauthorised actions, action outcomes,
and recovery latency on versioned synthetic scenarios. Record scenario seeds,
timestamps, commit, environment, and failures. Compare repeated experiments before
claiming improvements; no baseline or improvement has yet been measured.

Release the demonstrator only after the functional acceptance cases, security
negative tests, and applicable non-functional gates pass. Open assumptions and
phase blockers are tracked in [DEVELOPMENT_ROADMAP.md](../DEVELOPMENT_ROADMAP.md).
