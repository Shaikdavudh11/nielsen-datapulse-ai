# Security architecture

Status: required project controls, not an audit result, certification, or a claim
about Nielsen systems. Applies to decisions D-07, D-08, and D-12 and requirements
FR-01/FR-10–FR-14 and NFR-07–NFR-10.

## Trust boundaries and data classification

| Boundary | Trust rule |
| --- | --- |
| Browser -> backend | Browser requests, displayed permissions, IDs, and model text are untrusted; authenticate and authorise every server operation. |
| Source adapter -> telemetry | Validate machine identity, source scope, event schema, size, timestamps, and replay identity. Logs are data, never executable instructions. |
| Backend -> PostgreSQL | Parameterised queries and module-owned repositories; runtime credentials cannot migrate schemas or alter audit history. |
| Backend -> LLM/tool provider | Send only allowed redacted evidence; provider outputs cannot grant permissions or dispatch mutations. |
| Backend -> infrastructure executor | Separate narrowly scoped capability, typed allowlisted operations, and a valid consumed approval/attempt. |
| Public entry point -> supporting infrastructure | PostgreSQL, broker, object store, metrics, logs, and administrative ports are private and separately authenticated. |
| CI/deployment -> runtime | Least-privilege build/deploy identities; no untrusted PR gains secrets or cloud-write credentials. |

Public data: source code, synthetic fixtures, and reviewed documentation.
Restricted operational data: actor IDs, scoped evidence, traces, investigations,
approval/audit records. Secret data: passwords, tokens, private keys, connection
strings with credentials. Real personal, audience, household, client, and Nielsen
proprietary data are prohibited in the baseline. Redaction is defence in depth,
not permission to ingest prohibited datasets.

## Identity and access model

Use a single-organisation deployment with resource/environment scopes. Hosted use
requires a selected OIDC identity provider and validated issuer, audience, expiry,
signature/allowed algorithms, and revocation/session policy. Human login uses an
authorisation-code flow with PKCE/state/nonce where applicable and backend-managed
sessions in HttpOnly, Secure, SameSite cookies. Mutating cookie-authenticated
requests also require CSRF protection and origin validation. Do not store bearer
credentials in browser local storage.

The provider/session library is a P3 gate. Before that, any development identity
stub is test/loopback-only, clearly labelled, and cannot start in hosted mode.
Do not build a custom password database. Machine ingestion uses separately scoped,
rotatable credentials; identity cannot be supplied solely by an event body.

| Role | Allowed capabilities | Explicit limits |
| --- | --- | --- |
| Viewer | Read authorised registry/health/incident summaries and permitted evidence | No mutations; sensitive evidence requires explicit read scope. |
| Operator | Maintain assigned catalogue entries, acknowledge/investigate, run allowed demo scenarios, request proposals | Cannot approve own request or directly invoke executors. |
| Approver | Review/approve/reject/revoke proposals for assigned targets | Must be a different principal from requester; approval is not permission to alter a proposal. |
| Administrator | Manage configuration and grants through audited operations | No implicit bypass of approval or self-approval rules; no runtime DDL. |
| Ingestion principal | Submit allowed event kinds for assigned sources/pipelines | No interactive UI, approval, investigation, or execution authority. |
| Worker principal | Process stored job scopes using backend use cases | Cannot expand the scope or mint human approval. |

Human roles may coexist, but separation of requester and approver is checked by
principal identity. Local demonstrations use two distinct test identities.
Resource checks apply to reads, exports, evidence objects, and tools, not just
mutations. Deny by default and re-evaluate access for every operation; these
principles align with [OWASP authorisation guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## Security control register

| ID | Required control | Verification |
| --- | --- | --- |
| SEC-01 | Central authentication plus backend role/resource authorisation; bounded sessions and credential rotation | Anonymous, expired, wrong audience, revoked, viewer-write, and cross-resource tests. |
| SEC-02 | Input schemas, parameterised queries, escaped UI output, pagination and request/time/concurrency limits | Malformed JSON, injection, stored script, oversize, overload, and error-redaction fixtures. |
| SEC-03 | Secrets injected externally; no `.env`/credentials in Git, logs, images, prompts, or frontend bundles | Secret scan and synthetic credential canaries across all outputs; inspect build configuration. |
| SEC-04 | Restricted network access, TLS for hosted traffic and managed connections; authenticated private support services | Network reachability and unauthorised connection tests; explicit local loopback-only exceptions. |
| SEC-05 | Immutable scoped approvals bound to exact action parameters and current preconditions | Self-approval, replay, expiry, revocation, role removal, target drift, digest tampering, and concurrency tests. |
| SEC-06 | Typed action allowlist and minimum target permissions; no arbitrary commands | Unsupported action/parameter/target tests, conditional dispatch and unknown-outcome reconciliation. |
| SEC-07 | Append-only runtime audit; atomic audit for domain mutations; restricted retention/backup roles | Rollback on audit persistence failure; deny audit updates/deletes; timed restore and approval invalidation. |
| SEC-08 | LLM/tool isolation, evidence provenance, output schema validation, and token/tool/time budgets | Injected log instructions, forged evidence, forbidden tools, provider timeout, and budget exhaustion. |
| SEC-09 | Safe adapter endpoints and object keys; deny SSRF/path traversal and unauthorised egress | Unlisted hosts, redirects, metadata endpoints, loopback/private addresses outside the approved network set, and path traversal cases. |
| SEC-10 | Build/dependency integrity and deployment approval | Pinned lockfiles/images, secret/dependency checks, least-privilege CI tokens, reviewed migration/deploy plans. |

## Approval and execution security

Proposals contain a canonical digest covering action/catalogue version, target and
environment, typed parameters, resource version/preconditions, incident, evidence
snapshot, policy, expiry, rollback limits, and verification plan. Show these fields
to the approver before recording a decision. A new version requires new approval.

At dispatch, verify the approver still has scope, the requester's proposal remains
valid, the incident and resource preconditions still allow the operation, the
approval has not expired/revoked/been consumed, and execution is enabled for the
deployment epoch. Lock/claim the approval and attempt atomically with audit before
any side effect. Target preconditions must also be enforceable by the executor;
a preflight database check alone cannot eliminate a race in an external system.

Default to recommendation/dry-run mode. Enable the first executor only for bounded
synthetic-run retry. Provide an operator kill switch that blocks new dispatch;
document that it cannot cancel an operation already accepted externally. Privileged
infrastructure actions, cloud creation/deletion, and arbitrary shell execution are
outside the baseline. A future adapter gets only the exact permissions its action
needs, not administrator credentials or a Docker socket/cluster-admin grant.

Never automatically retry an ambiguous non-idempotent action. Executor idempotency
and reconciliation semantics are mandatory before enablement. A recovery or
compensation action is itself subject to the approved scope and policy. A database
restore invalidates prior approvals and leaves dispatch disabled until reconciliation.

## AI and tool security

Retrieved logs, documents, error messages, and tool responses may contain malicious
instructions. Keep them separate from system/tool policy; treat them as quoted
evidence. Sanitisation and prompt wording alone cannot guarantee safety. Backend
authorisation, fixed tool schemas, target allowlists, and lack of mutation authority
enforce the boundary. This approach is informed by
[OWASP prompt-injection guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html).

The model cannot choose arbitrary URLs, SQL, shell commands, filesystem paths,
credentials, cloud accounts, or tool servers. MCP, if later adopted, does not confer
trust: pin allowed server/tool definitions, enforce user/resource scope, validate
inputs/outputs, and apply the same budgets. Never allow dynamically suggested tools
to expand privileges. No secrets or unrestricted raw logs are sent to the provider.

Record redaction version, evidence references, prompt-template/model identifiers,
usage and safe error details. Retain only the minimum necessary content. Verify
provider data-handling terms and account configuration before using a live model;
no legal/compliance assurance is implied by this design.

## Operational safeguards and residual risks

Use least-privilege runtime/migration/maintenance/backup credentials. Keep backups
encrypted and access controlled; do not put secrets in Terraform variables/state
committed to Git. Rotate credentials through external secret injection; never expose
values in diagnostics. Use narrowly scoped temporary cloud identities for future
deployment automation and review infrastructure plans before apply/destroy.

The modular monolith shares a process and database trust boundary. Code compromise
or a privileged database administrator can bypass application-level controls; this
is not a high-assurance isolation system. Evidence can be incomplete or wrong,
redaction can miss data, and models can hallucinate. Limit blast radius with
synthetic-only inputs, target scopes, disabled-by-default execution, independent
verification, and negative tests. Record residual risks before any hosted rollout.
