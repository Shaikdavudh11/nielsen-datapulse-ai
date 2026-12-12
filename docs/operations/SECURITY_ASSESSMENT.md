# Security Assessment

Date: 2026-12-13

Scope: security and production hardening review for the Nielsen
DataPulse AI portfolio project. This assessment covers repository controls only;
no AWS resources were provisioned and no claim is made about Nielsen systems.

## Executive summary

No open critical finding remains in the implemented local scope. The release is
still gated for hosted production because authentication/RBAC provider selection
and live restore drills are intentionally deferred project phases.

## Findings fixed before release

| Severity | Area | Finding | Resolution |
| --- | --- | --- | --- |
| High | API security | Responses lacked several standard defensive browser headers. | Central middleware now adds referrer, frame, permissions and restrictive CSP headers. |
| High | CI security | Containers were built but not image-scanned. | PR validation now runs Trivy image scans for backend and frontend images. |
| Medium | Network least privilege | Application egress rules did not explicitly document database and Kafka-only data-plane access. | Terraform now scopes application egress to HTTPS, PostgreSQL and Kafka-compatible transport. |
| Medium | Recovery | Artifact storage did not include versioning/lifecycle recovery controls. | Terraform now enables S3 bucket versioning and expires older noncurrent versions. |

## Validated controls

- Authentication and RBAC are defined as a release gate in the security
  architecture. Hosted public mutation remains blocked until identity is
  implemented and tested.
- Secret management relies on environment injection, ignored local files and no
  committed `.tfvars`, Terraform state, plans or `.env` files.
- Input validation uses Pydantic/FastAPI schemas and domain constructors for
  trusted state. Database access remains through SQLAlchemy repositories.
- Audit logging is implemented for domain mutations, investigations, remediation
  proposals, approvals and execution attempts.
- Dependency scanning is present for npm, Python requirements and dependency
  review. Static analysis uses CodeQL.
- Container scanning is present for both backend and frontend CI images.
- Docker Compose is validated as configuration only in CI; no workflow pushes
  images.
- Network restrictions keep database, object storage and broker dependencies
  private in the blueprint.
- Backup and recovery procedures are documented in
  `docs/development/BACKUP_RECOVERY.md`.

## AI tool permission review

The AI investigation provider can select only fixed read-only evidence tools:
pipeline status, Kafka lag, ETL job status and Kubernetes signal summaries. Tool
arguments are empty and backend-owned. The model cannot supply URLs, SQL, shell
commands, filesystem paths, credentials, cloud accounts, MCP servers, arbitrary
tool names or remediation actions.

Untrusted logs, event payloads and external data are projected into bounded
evidence summaries. They do not become system policy, approval authority, tool
authority, or action parameters. Existing tests cover forged IDs, prompt-injection
claims, forbidden tool calls, raw secret leakage and Kubernetes payload
projection.

## Residual risks and release gates

- Hosted authentication/RBAC is not yet implemented. Do not expose hosted write
  APIs or remediation execution until SEC-01 tests pass.
- Terraform was validated offline only. Real deployment needs a reviewed plan,
  explicit approval and environment-specific state management.
- Backup/restore was documented but not exercised against a live AWS account.
- CI image scanning validates built images, but production image signing and
  registry promotion policy remain future deployment work.
- Live LLM provider behavior is bounded by schema validation, but external model
  availability and provider account settings must be reviewed before hosted use.

## Release decision

Local security hardening is acceptable for repository validation. Hosted
production release is not approved until identity, restore drills, reviewed cloud
deployment and production secret management are implemented and verified.
