# Project foundation

Status: foundation specification (Prompt 01).

## Objective

Establish the public `nielsen-datapulse-ai` GitHub repository under the
authenticated owner's account and a reproducible starting layout for an
independent engineering portfolio project.

## Scope

- Verify Git, GitHub CLI, and GitHub authentication.
- Reuse the existing local repository and preserve its master-instructions commit.
- Check whether the GitHub repository exists before creating a public repository.
- Configure `origin` and push the foundation commit to the default branch.
- Create the directory layout documented in the root README. Track empty
  directories with `.gitkeep` files.
- Add the README and `.gitignore`; preserve the existing `AGENTS.md` instructions.
- Present a license recommendation and add `LICENSE` only after owner approval.

## Architecture constraints

Use a modular monolith: one Next.js frontend, one primary FastAPI backend, one
PostgreSQL database, and internally separated business modules with explicit
interfaces. Background workloads must reuse the backend codebase and domain
modules. Supporting infrastructure is not independently developed business
software.

This project is not affiliated with or endorsed by Nielsen and has no access to
Nielsen's private infrastructure.

## Out of scope

Application scaffolding, dependency installation, backend module design, shared
directories, CI workflows, infrastructure provisioning, and feature development
belong to later specifications. The initial directories are placeholders only.

## Acceptance and verification

1. GitHub reports the repository as public under the verified account.
2. The local repository has an `origin` remote pointing to that repository.
3. Every requested leaf directory exists and contains a tracked placeholder.
4. `README.md` and `AGENTS.md` describe the project and engineering constraints.
5. Ignore rules cover environment files, credentials, generated outputs, and
   infrastructure state; dependency lockfiles remain trackable.
6. Reviewed tracked files contain no secrets or credentials.
7. The foundation commit uses Conventional Commits and is pushed to the default
   branch. Local HEAD and the remote branch resolve to the same commit.
8. `git diff --check` passes and the working tree is clean after publication.

Validate the directory layout, ignore behavior, staged contents, and remote Git
state. Runtime tests are not applicable until application code is introduced.
