# Feature Specification: Live Telemetry SSE Stream, SVG Charts And Trace Inspector

## Summary

Provide real-time observability directly inside the modular monolith UI via a
bounded Server-Sent Events (SSE) endpoint, structured time-series data, accessible
SVG charts, and an OpenTelemetry-style trace-correlated log inspector.

## Backend Endpoints

- `GET /api/v1/platform/telemetry/series`:
  - Returns recent `TelemetryPoint` samples (`consumer_lag`, `lag_threshold`,
    `throughput_per_sec`, `freshness_seconds`, `freshness_threshold`, `completeness`,
    `trace_id`, `span_id`) and structured `TraceLogEntry` rows.
  - Clearly tags `source` (`simulation` when standalone, or `observed` when reading
    real database metrics).
- `GET /api/v1/platform/telemetry/stream`:
  - Returns `text/event-stream` (`Cache-Control: no-store`) emitting bounded
    `event: telemetry` payloads at a validated interval (`50..5000ms`) up to `count`
    samples (`1..30`) per connection to avoid unbounded server loops.

## Frontend Capabilities

- Accessible SVG charts displaying consumer lag against the `max_lag` threshold,
  processing throughput, and freshness age.
- Live `EventSource` SSE toggle (`Stream live (SSE)` / `Pause stream`) updating the
  charts and trace log inspector incrementally.
- Trace-correlated log inspector displaying `trace_id`, `span_id`, `request_id`,
  component, event name, and duration.
