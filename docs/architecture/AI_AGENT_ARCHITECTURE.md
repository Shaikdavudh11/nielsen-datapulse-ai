# AI Agent Architecture

The AI workflow is evidence-based and bounded. The backend, not the model,
controls available tools, evidence scope and authorization.

## Responsibilities

- collect scoped evidence from reliability snapshots, ETL history, Kafka status
  and Kubernetes projections
- produce cited investigation findings
- abstain when evidence is missing
- rank root cause hypotheses through deterministic temporal correlation
- never approve, dispatch or execute remediation

## Tool Boundaries

Allowed investigation tools are fixed and read-only:

- pipeline status
- Kafka lag summary
- ETL job status
- Kubernetes signal summary

The model cannot provide arbitrary URLs, SQL, shell commands, filesystem paths,
credentials, cloud accounts, MCP servers or remediation actions.

## Prompt Injection Resistance

Logs, event payloads, external data and tool responses are treated as quoted
evidence. Provider output cannot grant permissions, create tools, change action
policy or bypass human approval. Tests cover forged claims, forbidden tools and
untrusted Kubernetes payload projection.
