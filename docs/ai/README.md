# AI Documentation

## Agent Responsibilities

The DataOps investigation agent summarizes bounded evidence, cites findings,
reports evidence gaps and produces investigation records. It does not execute
actions, approve remediation, modify incidents or claim causation without evidence.

## Tool Definitions

Available investigation tools are fixed read-only backend capabilities:

- pipeline status
- Kafka lag
- ETL job status
- Kubernetes signal summary

Tool arguments are backend-owned. Unknown tools are rejected.

## MCP Integration

MCP is an architectural option, not a privileged bypass. Any future MCP server
must be pinned, allowlisted, scoped to user/resource permissions and subject to
the same input/output validation as built-in tools.

## Evidence Collection

Evidence comes from reliability snapshots, ETL history, Kafka status, Kubernetes
projections, dependency graphs and stored incident context. Untrusted logs and
external payloads are treated as data, not instructions.

## Approval Policies

Remediation approval is separate from investigation. Disruptive actions require
human approval, permission checks, immutable action parameters, audit records and
post-action recovery verification.

## Safety Controls

Safety controls include prompt-injection tests, redaction, fixed schemas, token
budgets, provider output validation, no secret prompts and no mutation authority
for the model.

## Evaluation Methodology

Failure evaluation uses deterministic synthetic scenarios in
`datapulse.failure_evaluation_demo`. Results disclose simulation scope and must
not be presented as production measurements.
