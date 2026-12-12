# Changelog

All notable local project changes are summarized here. The repository uses
Conventional Commits; see Git history for exact commits.

## Unreleased

- Added release-readiness documentation, root contribution/security files,
  documentation indexes and final project report.
- Updated the frontend production build script to use the verified webpack build
  path after Turbopack failed on local port binding in the validation environment.
- Current local branch is ahead of `origin/main`; no public release has been
  published from this workspace.

## Local Implementation Milestones

- `feat(evaluation): add repeatable failure simulations`
  - Adds fifteen deterministic failure/recovery scenarios and exportable reports.
- `security(hardening): complete production security review`
  - Adds API security headers, CI image scanning, Terraform storage/network
    hardening and security assessment documentation.
- `ci(infra): add terraform and pull request validation`
  - Adds AWS Terraform blueprint and GitHub Actions PR validation.
- `feat(reporting): add finops report generation`
  - Adds operational reports and simulated FinOps cost intelligence.
- `feat(remediation): add controlled recovery workflow`
  - Adds approval-gated remediation, execution history and recovery verification.

Earlier commits implement the application foundation, database/audit, streaming,
ETL, reliability detection, investigation, root cause analysis, observability and
local setup documentation.
