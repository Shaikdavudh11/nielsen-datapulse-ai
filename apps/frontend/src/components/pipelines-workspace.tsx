"use client";

import { useState } from "react";
import { Database, GitBranch, Play, ShieldAlert, Workflow } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  LoadingWorkspace,
  MetricTile,
  StatusPill,
  UnavailableWorkspace,
  WorkspaceHeader,
  formatPercent,
  titleCase,
} from "@/components/platform-ui";
import { TelemetryChartsPanel } from "@/components/telemetry-charts";
import { usePlatformResource } from "@/hooks/use-platform-resource";
import {
  ApiError,
  fetchPipelinesWorkspace,
  simulatePipeline,
  type PipelineSimulationRequest,
  type PipelineSimulationResponse,
} from "@/lib/api/client";
import { cn } from "@/lib/utils";

const PRESETS: {
  id: PipelineSimulationRequest["preset"];
  label: string;
  summary: string;
}[] = [
  {
    id: "healthy",
    label: "Healthy baseline",
    summary: "Zero lag, complete ETL dataset, zero rule breaches.",
  },
  {
    id: "degraded_baseline",
    label: "Degraded demo",
    summary: "Lag breach, freshness delay, duplicates, and partial dataset.",
  },
  {
    id: "all_eight_failures",
    label: "All 8 failure rules",
    summary: "Triggers all 8 deterministic reliability rules simultaneously.",
  },
  {
    id: "consumer_lag",
    label: "Consumer lag spike",
    summary: "High Kafka consumer lag and freshness delay.",
  },
  {
    id: "schema_drift",
    label: "Schema drift to DLQ",
    summary: "Rejects schema_version=2 payload into the dead-letter topic.",
  },
  {
    id: "incomplete_dataset",
    label: "Incomplete dataset",
    summary: "Drops manifest event so completeness falls below 100%.",
  },
  {
    id: "etl_failure",
    label: "ETL retry exhaustion",
    summary: "Simulates 3 failed ETL attempts with incomplete_input error.",
  },
];

export function PipelinesWorkspace() {
  const { state, refresh } = usePlatformResource(
    fetchPipelinesWorkspace,
    "The pipelines workspace could not be loaded.",
  );
  const [simulation, setSimulation] =
    useState<PipelineSimulationResponse | null>(null);
  const [preset, setPreset] =
    useState<PipelineSimulationRequest["preset"]>("degraded_baseline");
  const [batchSize, setBatchSize] = useState(6);
  const [injectDuplicate, setInjectDuplicate] = useState(false);
  const [injectSchemaDrift, setInjectSchemaDrift] = useState(false);
  const [dropLastForEtl, setDropLastForEtl] = useState(false);
  const [running, setRunning] = useState(false);
  const [simError, setSimError] = useState<string | null>(null);

  if (state.status === "loading") {
    return <LoadingWorkspace label="Loading pipelines workspace" />;
  }
  if (state.status === "unavailable") {
    return (
      <UnavailableWorkspace
        title="Pipelines workspace unavailable"
        error={state.error}
        onRetry={() => void refresh()}
      />
    );
  }

  const { runtime, baseline } = state.data;
  const selectedPreset =
    PRESETS.find((item) => item.id === preset) ?? PRESETS[0];

  function selectPreset(nextPreset: PipelineSimulationRequest["preset"]) {
    setPreset(nextPreset);
    setSimulation(null);
    setSimError(null);
  }

  async function handleSimulate() {
    setRunning(true);
    setSimError(null);
    try {
      const response = await simulatePipeline({
        preset,
        batch_size: batchSize,
        seed: 42,
        inject_duplicate: injectDuplicate,
        inject_schema_drift: injectSchemaDrift,
        drop_last_for_etl: dropLastForEtl,
      });
      setSimulation(response.data);
    } catch (error) {
      setSimError(
        error instanceof ApiError
          ? error.message
          : "Pipeline simulation failed.",
      );
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-7">
      <WorkspaceHeader
        eyebrow="Streaming, ETL & Deterministic Reliability"
        title="Pipelines & data quality"
        description="Select a pipeline scenario and fault-injection options, then click Run simulation to generate synthetic audience events, run deterministic ETL, and evaluate all eight reliability rules."
        onRefresh={() => {
          setSimulation(null);
          void refresh();
        }}
      />

      <section className="grid gap-3 md:grid-cols-4">
        <MetricTile
          label="Kafka topic"
          value={baseline.stream_config.topic}
          detail={`DLQ: ${baseline.stream_config.dlq_topic}`}
        />
        <MetricTile
          label="ETL job state"
          value={simulation ? titleCase(simulation.etl.state) : "Pending run"}
          detail={
            simulation
              ? `Expected ${simulation.etl.expected_events}, actual ${simulation.etl.actual_events}`
              : `Selected: ${selectedPreset.label}`
          }
        />
        <MetricTile
          label="Open rule breaches"
          value={simulation ? simulation.open_incident_rules.length : "—"}
          detail={
            simulation
              ? "of 8 deterministic rules"
              : "Click Run simulation to evaluate"
          }
        />
        <MetricTile
          label="Stack runtime mode"
          value={
            runtime.stack_mode === "live_local_stack"
              ? "Live Local Stack"
              : "Standalone Demo"
          }
          detail={
            runtime.stack_mode === "live_local_stack"
              ? `Receipts ${runtime.receipt_count} · ETL ${runtime.etl_job_count} · MinIO ${runtime.object_count} · Consumer ${titleCase(runtime.consumer_status)}`
              : `PostgreSQL/MinIO offline · Consumer: ${titleCase(runtime.consumer_status)}`
          }
        />
      </section>

      {runtime.stack_mode === "live_local_stack" ? (
        <section className="rounded-lg border border-[#b8dacb] bg-[#edf7f2] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-xs font-semibold text-primary">
                Live Local Stack connected
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                PostgreSQL stored {runtime.stored_receipt_count}/
                {runtime.receipt_count} receipts and{" "}
                {runtime.completed_job_count}/{runtime.etl_job_count} completed
                ETL jobs ({runtime.failed_job_count} failed); MinIO indexed{" "}
                {runtime.object_count} object(s).
              </p>
            </div>
            <StatusPill status={runtime.stack_mode} />
          </div>
          {runtime.sample_object_keys.length > 0 ? (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {runtime.sample_object_keys.map((key) => (
                <span
                  key={key}
                  className="break-all rounded bg-white/80 px-2 py-0.5 font-mono text-[11px] text-primary"
                >
                  {key}
                </span>
              ))}
            </div>
          ) : null}
        </section>
      ) : null}

      <section className="rounded-lg border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold">
              Interactive pipeline & failure simulator
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Choose one of the 7 scenarios below, adjust options if needed, and
              click Run simulation to execute and inspect the full analysis.
            </p>
          </div>
          <Button disabled={running} onClick={() => void handleSimulate()}>
            <Play size={14} />
            {running ? "Running simulation…" : "Run simulation"}
          </Button>
        </div>

        <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {PRESETS.map((item) => (
            <button
              key={item.id}
              type="button"
              aria-pressed={preset === item.id}
              onClick={() => selectPreset(item.id)}
              className={cn(
                "rounded-lg border p-3 text-left transition-colors",
                preset === item.id
                  ? "border-primary bg-[#edf7f2]"
                  : "hover:bg-muted/60",
              )}
            >
              <p className="text-xs font-semibold">{item.label}</p>
              <p className="mt-1 text-[11px] leading-4 text-muted-foreground">
                {item.summary}
              </p>
            </button>
          ))}
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-5 border-t pt-4 text-xs">
          <label className="flex items-center gap-2">
            <span className="text-muted-foreground">Batch size:</span>
            <select
              aria-label="Batch size"
              value={batchSize}
              onChange={(event) => {
                setBatchSize(Number(event.target.value));
                setSimulation(null);
              }}
              className="rounded border bg-background px-2 py-1"
            >
              {[2, 4, 6, 10, 15, 20].map((count) => (
                <option key={count} value={count}>
                  {count} events
                </option>
              ))}
            </select>
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={injectDuplicate}
              onChange={(event) => {
                setInjectDuplicate(event.target.checked);
                setSimulation(null);
              }}
            />
            Inject duplicate replay
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={injectSchemaDrift}
              onChange={(event) => {
                setInjectSchemaDrift(event.target.checked);
                setSimulation(null);
              }}
            />
            Inject schema_version=2 drift
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={dropLastForEtl}
              onChange={(event) => {
                setDropLastForEtl(event.target.checked);
                setSimulation(null);
              }}
            />
            Drop 1 record before ETL
          </label>
        </div>
        {simError && (
          <p className="mt-3 text-xs text-destructive">{simError}</p>
        )}
      </section>

      {!simulation ? (
        <section className="rounded-lg border border-dashed bg-card p-6 text-center">
          <p className="text-sm font-semibold">
            Ready to simulate: {selectedPreset.label}
          </p>
          <p className="mx-auto mt-2 max-w-xl text-xs leading-5 text-muted-foreground">
            {selectedPreset.summary} Click <strong>Run simulation</strong> above
            to generate {batchSize} synthetic events, execute deterministic ETL
            transformation, and evaluate all 8 reliability rules.
          </p>
        </section>
      ) : (
        <section className="grid gap-4 xl:grid-cols-2">
          <div className="min-w-0 rounded-lg border bg-card p-5">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="flex size-9 items-center justify-center rounded-lg bg-[#edf7f2] text-primary">
                  <GitBranch size={18} aria-hidden="true" />
                </span>
                <div>
                  <h2 className="text-sm font-semibold">
                    8 deterministic reliability rules
                  </h2>
                  <p className="text-xs text-muted-foreground">
                    No LLM calculations; window{" "}
                    {simulation.policy.window_seconds}s
                  </p>
                </div>
              </div>
              <StatusPill
                status={
                  simulation.open_incident_rules.length > 0
                    ? "degraded"
                    : "healthy"
                }
              />
            </div>
            <div className="mt-4 space-y-2">
              {simulation.rule_results.map((rule) => (
                <div
                  key={rule.rule}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2.5 text-xs"
                >
                  <div className="min-w-0">
                    <p className="font-semibold">{titleCase(rule.rule)}</p>
                    <p className="text-[11px] text-muted-foreground">
                      Value: {String(rule.value ?? "null")} · Threshold:{" "}
                      {String(rule.threshold ?? "null")}
                    </p>
                  </div>
                  <StatusPill status={rule.status} />
                </div>
              ))}
            </div>
          </div>

          <div className="min-w-0 space-y-4">
            <div className="min-w-0 rounded-lg border bg-card p-5">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="flex size-9 items-center justify-center rounded-lg bg-[#f0f5ff] text-[#335c9c]">
                    <Workflow size={18} aria-hidden="true" />
                  </span>
                  <div>
                    <h2 className="text-sm font-semibold">
                      ETL lifecycle & dataset publication
                    </h2>
                    <p className="text-xs text-muted-foreground">
                      States: {simulation.stream_config.etl_states.join(" → ")}
                    </p>
                  </div>
                </div>
                <StatusPill status={simulation.etl.state} />
              </div>

              <div className="mt-4 flex flex-wrap gap-2">
                {simulation.etl.history.map((step, index) => (
                  <span
                    key={`${step}-${index}`}
                    className="rounded-md border bg-muted/50 px-2.5 py-1 text-xs font-medium"
                  >
                    {step}
                  </span>
                ))}
              </div>

              {simulation.etl.error_code && (
                <p className="mt-3 rounded-md bg-[#fff1ed] px-3 py-2 text-xs text-destructive">
                  ETL rejected publication: {simulation.etl.error_code}{" "}
                  (expected {simulation.etl.expected_events}, received{" "}
                  {simulation.etl.actual_events})
                </p>
              )}

              {simulation.etl.output_key && (
                <div className="mt-3 rounded-md border bg-muted/40 p-3 font-mono text-[11px]">
                  <p className="truncate">
                    Object key: {simulation.etl.output_key}
                  </p>
                  <p className="mt-1 truncate text-muted-foreground">
                    SHA-256: {simulation.etl.dataset_digest}
                  </p>
                </div>
              )}

              {simulation.etl.rows.length > 0 && (
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b text-muted-foreground">
                        <th className="py-2 pr-3 font-medium">Source</th>
                        <th className="py-2 pr-3 font-medium">Content</th>
                        <th className="py-2 pr-3 font-medium">Format</th>
                        <th className="py-2 pr-3 font-medium">Play</th>
                        <th className="py-2 pr-3 font-medium">Pause</th>
                        <th className="py-2 font-medium">Complete</th>
                      </tr>
                    </thead>
                    <tbody>
                      {simulation.etl.rows.slice(0, 6).map((row) => (
                        <tr
                          key={`${row.source_id}-${row.content_id}-${row.event_date}`}
                          className="border-b last:border-0"
                        >
                          <td className="py-2 pr-3 font-mono text-[11px]">
                            {row.source_id}
                          </td>
                          <td className="py-2 pr-3 font-mono text-[11px]">
                            {row.content_id}
                          </td>
                          <td className="py-2 pr-3">
                            {titleCase(row.media_format)}
                          </td>
                          <td className="py-2 pr-3">{row.play}</td>
                          <td className="py-2 pr-3">{row.pause}</td>
                          <td className="py-2">{row.complete}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="min-w-0 rounded-lg border bg-card p-5">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="flex size-9 items-center justify-center rounded-lg bg-[#fff8ed] text-[#8a5a12]">
                    <Database size={18} aria-hidden="true" />
                  </span>
                  <div>
                    <h2 className="text-sm font-semibold">
                      Synthetic audience stream & DLQ
                    </h2>
                    <p className="text-xs text-muted-foreground">
                      Processed {simulation.processed_count} · Duplicates
                      skipped {simulation.duplicate_skipped_count} · DLQ
                      rejected {simulation.dlq_rejected_count}
                    </p>
                  </div>
                </div>
                <span className="text-xs text-muted-foreground">
                  Completeness{" "}
                  {formatPercent(simulation.snapshot.completeness ?? 0)}
                </span>
              </div>

              {simulation.dlq_reasons.length > 0 && (
                <div className="mt-3 space-y-1">
                  {simulation.dlq_reasons.map((reason) => (
                    <p
                      key={reason}
                      className="flex items-center gap-2 rounded-md bg-[#fff8ed] px-3 py-2 text-xs text-[#8a5a12]"
                    >
                      <ShieldAlert size={14} aria-hidden="true" />
                      {reason}
                    </p>
                  ))}
                </div>
              )}

              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b text-muted-foreground">
                      <th className="py-2 pr-3 font-medium">Event ID</th>
                      <th className="py-2 pr-3 font-medium">Source</th>
                      <th className="py-2 pr-3 font-medium">Content</th>
                      <th className="py-2 pr-3 font-medium">Type</th>
                      <th className="py-2 font-medium">Schema</th>
                    </tr>
                  </thead>
                  <tbody>
                    {simulation.events.slice(0, 5).map((event) => (
                      <tr
                        key={event.event_id}
                        className="border-b last:border-0"
                      >
                        <td className="py-2 pr-3 font-mono text-[11px]">
                          {event.event_id.slice(0, 8)}…
                        </td>
                        <td className="py-2 pr-3 font-mono text-[11px]">
                          {event.source_id}
                        </td>
                        <td className="py-2 pr-3 font-mono text-[11px]">
                          {event.content_id}
                        </td>
                        <td className="py-2 pr-3">{event.event_type}</td>
                        <td className="py-2">v{event.schema_version}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </section>
      )}

      <TelemetryChartsPanel />
    </div>
  );
}
