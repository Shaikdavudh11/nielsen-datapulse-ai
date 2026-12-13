# Feature Specification: Bounded MCP Tool Server And Prompt-Injection Red-Team Sandbox

## Summary

Expose the four read-only DataOps investigation tools through a Model Context
Protocol (MCP) JSON-RPC 2.0 server inside the existing modular monolith, and
provide an interactive prompt-injection red-team sandbox to verify untrusted log
isolation.

## MCP Server Contract (`datapulse.mcp`)

- JSON-RPC 2.0 methods over stdio (`python -m datapulse.mcp_cli`) and inspected via
  `GET /api/v1/platform/mcp/tools`:
  - `initialize`
  - `tools/list`
  - `tools/call`
- Four allowlisted read-only tools:
  - `datapulse_pipeline_evidence`
  - `datapulse_kafka_evidence`
  - `datapulse_etl_evidence`
  - `datapulse_kubernetes_evidence`
- Strict schema validation (`extra="forbid"`), zero shell/network/SQL/remediation tools,
  and deterministic rejection of unknown tools or unapproved arguments.

## Prompt-Injection Red-Team Endpoint

- `POST /api/v1/platform/investigations/redteam`:
  - Accepts `{ scenario, untrusted_payload }`.
  - Detects and quarantines adversarial directives (instruction overrides, arbitrary
    remediation calls, SQL/shell smuggling, external URLs, metric fabrication).
  - Runs the bounded `DataOpsOrchestrator` strictly on SHA-256-hashed backend evidence,
    proving untrusted payload text never enters `findings` or triggers actions.
