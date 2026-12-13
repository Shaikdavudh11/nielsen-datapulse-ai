# Live Telemetry SSE And Observability Charts Guide

The **Live Telemetry & Trace Inspector** panel appears on **System status** (`/system`)
and **Pipelines & ETL** (`/pipelines`).

## Capabilities

1. **Time-Series SVG Charts**:
   - Plots **Consumer Lag** against the configured `max_lag` (`1000` records) threshold.
   - Plots **Processing Throughput** (`events/s`) and **Freshness Age** (`seconds`).
2. **Bounded Server-Sent Events (SSE)**:
   - Click **Stream live (SSE)** to connect an `EventSource` to
     `GET /api/v1/platform/telemetry/stream`.
   - Each event streams an updated `TelemetryPoint` and `TraceLogEntry` directly into
     the charts and trace table without page reloads.
3. **Trace-Correlated Log Inspector**:
   - Displays structured events with `trace_id`, `span_id`, `request_id`, component,
     status level, and duration in milliseconds.
