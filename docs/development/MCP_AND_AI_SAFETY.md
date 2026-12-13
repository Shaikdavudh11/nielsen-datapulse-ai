# MCP Tool Server And AI Safety Guide

Nielsen DataPulse AI exposes its four read-only investigation tools as a bounded
Model Context Protocol (MCP) JSON-RPC 2.0 server inside the backend package.

## Running The Stdio MCP Server

From `apps/backend`:

```sh
uv run python -m datapulse.mcp_cli
```

Supported JSON-RPC methods: `initialize`, `tools/list`, and `tools/call`.

## Allowed Read-Only MCP Tools

| Tool name | Capability | Mutating / external access |
| --- | --- | --- |
| `datapulse_pipeline_evidence` | Deterministic 8-rule snapshot | None (read-only) |
| `datapulse_kafka_evidence` | Consumer lag & group health | None (read-only) |
| `datapulse_etl_evidence` | Job state & attempt history | None (read-only) |
| `datapulse_kubernetes_evidence` | Allowlisted workload pod status | None (read-only) |

## Prompt-Injection Red-Team Sandbox

On **Investigations & RCA** (`/investigations`), use the **MCP Tool Catalog &
Prompt-Injection Red-Team Sandbox** to test adversarial payloads against
`POST /api/v1/platform/investigations/redteam` and confirm that untrusted log text
is quarantined while backend-rendered findings remain strictly grounded in evidence.
