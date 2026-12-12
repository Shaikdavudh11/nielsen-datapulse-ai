# Security and production hardening

Status: implemented local hardening and assessment. This feature does not claim a
hosted production release or access to private Nielsen infrastructure.

## Scope

This security-hardening feature requires a security review and release-blocking critical fixes across
authentication/RBAC posture, least privilege, secret management, API security,
audit logging, dependency and container scanning, Docker and network controls,
backup/recovery documentation, and AI tool permissions.

The implementation keeps the modular monolith boundary. No business microservice
or cloud provisioning step is introduced.

## Implemented controls

- API responses include defensive browser security headers from centralized
  middleware.
- Terraform now expresses application egress to only HTTPS endpoints, PostgreSQL
  and Kafka-compatible transport, with support services still private.
- The artifact bucket has server-side encryption, public access blocks, versioning
  and noncurrent-version expiration for recoverability.
- Pull request validation builds backend and frontend images locally and runs
  Trivy image scans in addition to dependency, CodeQL, filesystem, Terraform and
  Compose validation.
- AI investigation remains read-only and evidence-scoped. Untrusted logs, event
  payloads and external data are treated as quoted evidence, not policy or tool
  authority.
- Safe remediation remains approval-controlled with action policies, immutable
  proposals, execution history, audit events and independent recovery checks.

## Release gates

Hosted production exposure remains blocked until the selected identity provider,
session library and RBAC grants are implemented and verified. Until then, the
backend must not expose public mutating APIs or hosted remediation execution.

Any Terraform `apply`, cloud deployment, or destructive operation requires
explicit operator approval. The committed automation validates only; it does not
deploy or push images.

## Acceptance tests

- Security headers are asserted through the FastAPI integration test.
- Infrastructure tests verify storage/network hardening and PR workflow scanning.
- Existing investigation and remediation tests continue to verify prompt-injection
  resistance, forbidden tool handling, self-approval denial, failed recovery and
  successful recovery verification.
- Offline Terraform, Docker Compose, backend lint, type checks and tests are run
  before committing.
