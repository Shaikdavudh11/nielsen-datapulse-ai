# Security Policy

This project is an independent portfolio implementation and does not process
private Nielsen data. Do not submit real customer, audience, household, client,
credential or proprietary data to this repository or local demo stack.

## Supported Scope

Security review currently covers the local repository, deterministic demos,
Docker Compose configuration, Terraform blueprint validation and CI definitions.
Hosted production authentication/RBAC, live AWS deployment, image signing and
restore drills remain release gates.

## Reporting Vulnerabilities

Open a private advisory or contact the repository owner before publishing details.
Include:

- affected commit or file path
- reproduction steps
- impact
- whether secrets, credentials or real personal data are involved

Do not include live secrets in reports.

## Security Controls

- Environment-based configuration and ignored local secret files.
- Defensive API response headers.
- Pydantic validation and SQLAlchemy repositories.
- Append-only audit records for domain actions.
- Approval-gated remediation and recovery verification.
- AI tool allowlists, read-only evidence tools and prompt-injection defenses.
- GitHub Actions dependency, filesystem, CodeQL and container image scans.
- Terraform least-privilege IAM, private support services, encrypted storage and
  disabled-by-default expensive infrastructure.

See `docs/operations/SECURITY_ASSESSMENT.md` and
`specs/architecture/SECURITY_ARCHITECTURE.md` for details.
