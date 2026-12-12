

# FinOps and reliability reporting

This feature introduces read-only operational reporting and FinOps cost
intelligence inside the modular monolith. It does not add a reporting
microservice, a second data store, direct cloud mutations, or a live AWS billing
integration.

## Scope

The reporting module builds exportable report documents from existing bounded
domain contracts:

- pipeline health reports
- data freshness reports
- data quality reports
- incident timeline reports
- root cause reports
- remediation reports
- recovery verification reports
- cost optimisation reports

Reports are snapshots over available evidence. Missing or partial evidence remains
visible and must not be promoted to healthy, recovered, or cost-optimised.

## FinOps

Until a reviewed AWS billing integration exists, FinOps reports use simulated cost
snapshots. Simulated records include explicit source metadata and `actual_bill: false`; validation rejects simulated data marked as an actual bill. Reports must
say that simulated estimates are planning signals, not AWS invoices.

The cost analyser identifies:

- low-utilisation resources
- storage growth
- expensive workloads
- unexpected request or consumption spikes
- aggregate utilisation guidance when no threshold is crossed

Live AWS Cost Explorer or CUR integration remains deferred. When added, it must
be read-only, scoped, budgeted, documented, and distinguish estimate, amortised
cost and invoice semantics.

## Export

Report documents are exportable as JSON and Markdown. Export output is generated
from structured report models, not free-form provider prose. Cost reports retain
source and simulation disclosure in the exported document.

## Acceptance

Unit tests cover export, health/freshness/quality summaries, simulated cost
disclosure, idle resource detection, storage growth detection, expensive workload
detection, unexpected consumption detection and rejection of simulated data marked
as an actual bill. The local reporting demo generates a bundle with reliability
and simulated FinOps reports without external billing access.
