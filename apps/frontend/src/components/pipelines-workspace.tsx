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

  const active = simulation ?? state.data.baseline;
  const { runtime } = state.data;

  async function handleSimulate(
    chosenPreset: PipelineSimulationRequest["preset"] = preset,
  ) {
    setRunning(true);
    setSimError(null);
    setPreset(chosenPreset);
    try {
      const response = await simulatePipeline({
        preset: chosenPreset,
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
        description="Inspect synthetic media audience ingestion, deterministic ETL state transitions and dataset publication, and all eight configurable reliability rules."
        onRefresh={() => {
          setSimulation(null);
          void refresh();
        }}
      />

      <section className="grid gap-3 md:grid-cols-4">
        <MetricTile
          label="Kafka topic"
          value={active.stream_config.topic}
          detail={`DLQ: ${active.stream_config.dlq_topic}`}
        />
        <MetricTile
          label="ETL job state"
          value={titleCase(active.etl.state)}
          detail={`Expected ${active.etl.expected_events}, actual ${active.etl.actual_events}`}
        />
        <MetricTile
          label="Open rule breaches"
          value={active.open_incident_rules.length}
          detail="of 8 deterministic rules"
        />
        <MetricTile
          label="Runtime PostgreSQL / Consumer"
          value={runtime.database_ready ? "Connected" : "Standalone demo"}
          detail={`Consumer: ${titleCase(runtime.consumer_status)}`}
        />
      </section>

      <section className="rounded-lg border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold">
              Interactive pipeline & failure simulator
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Select any preset or fault injection toggle to run synthetic
              events through ETL transformation and all 8 reliability rules.
            </p>
          </div>
          <Button
            disabled={running}
            onClick={() => void handleSimulate(preset)}
          >
            <Play size={14} />
            {running ? "Running simulation…" : "Run simulation"}
          </Button>
        </div>

        <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {PRESETS.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => void handleSimulate(item.id)}
              className={cn(
                "rounded-lg border p-3 text-left transition-colors",
                active.preset === item.id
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
              onChange={(event) => setBatchSize(Number(event.target.value))}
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
              onChange={(event) => setInjectDuplicate(event.target.checked)}
            />
            Inject duplicate replay
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={injectSchemaDrift}
              onChange={(event) => setInjectSchemaDrift(event.target.checked)}
            />
            Inject schema_version=2 drift
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={dropLastForEtl}
              onChange={(event) => setDropLastForEtl(event.target.checked)}
            />
            Drop 1 record before ETL
          </label>
        </div>
        {simError && (
          <p className="mt-3 text-xs text-destructive">{simError}</p>
        )}
      </section>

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
                  No LLM calculations; window {active.policy.window_seconds}s
                </p>
              </div>
            </div>
            <StatusPill
              status={
                active.open_incident_rules.length > 0 ? "degraded" : "healthy"
              }
            />
          </div>
          <div className="mt-4 space-y-2">
            {active.rule_results.map((rule) => (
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
                    States: {active.stream_config.etl_states.join(" → ")}
                  </p>
                </div>
              </div>
              <StatusPill status={active.etl.state} />
            </div>

            <div className="mt-4 flex flex-wrap gap-2">
              {active.etl.history.map((step, index) => (
                <span
                  key={`${step}-${index}`}
                  className="rounded-md border bg-muted/50 px-2.5 py-1 text-xs font-medium"
                >
                  {step}
                </span>
              ))}
            </div>

            {active.etl.error_code && (
              <p className="mt-3 rounded-md bg-[#fff1ed] px-3 py-2 text-xs text-destructive">
                ETL rejected publication: {active.etl.error_code} (expected{" "}
                {active.etl.expected_events}, received{" "}
                {active.etl.actual_events})
              </p>
            )}

            {active.etl.output_key && (
              <div className="mt-3 rounded-md border bg-muted/40 p-3 font-mono text-[11px]">
                <p className="truncate">Object key: {active.etl.output_key}</p>
                <p className="mt-1 truncate text-muted-foreground">
                  SHA-256: {active.etl.dataset_digest}
                </p>
              </div>
            )}

            {active.etl.rows.length > 0 && (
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
                    {active.etl.rows.slice(0, 6).map((row) => (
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
                    Processed {active.processed_count} · Duplicates skipped{" "}
                    {active.duplicate_skipped_count} · DLQ rejected{" "}
                    {active.dlq_rejected_count}
                  </p>
                </div>
              </div>
              <span className="text-xs text-muted-foreground">
                Completeness {formatPercent(active.snapshot.completeness ?? 0)}
              </span>
            </div>

            {active.dlq_reasons.length > 0 && (
              <div className="mt-3 space-y-1">
                {active.dlq_reasons.map((reason) => (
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
                  {active.events.slice(0, 5).map((event) => (
                    <tr key={event.event_id} className="border-b last:border-0">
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
    </div>
  );
}
