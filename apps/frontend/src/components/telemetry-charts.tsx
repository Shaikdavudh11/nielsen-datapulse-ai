"use client";

import { useEffect, useRef, useState } from "react";
import { Activity, Pause, Radio } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusPill } from "@/components/platform-ui";
import { usePlatformResource } from "@/hooks/use-platform-resource";
import {
  fetchTelemetrySeries,
  getTelemetryStreamUrl,
  type TelemetrySeriesResponse,
} from "@/lib/api/client";

type Point = TelemetrySeriesResponse["points"][number];
type TraceEntry = TelemetrySeriesResponse["traces"][number];

function buildPolyline(
  values: number[],
  width: number,
  height: number,
  maxValue: number,
): string {
  if (values.length === 0) return "";
  const padX = 16;
  const padY = 14;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;
  const safeMax = Math.max(maxValue, 1);
  return values
    .map((value, index) => {
      const x =
        values.length === 1
          ? padX + plotW / 2
          : padX + (index / (values.length - 1)) * plotW;
      const clamped = Math.max(0, Math.min(value, safeMax));
      const y = padY + plotH - (clamped / safeMax) * plotH;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

function SvgSeriesChart({
  title,
  ariaLabel,
  values,
  threshold,
  unit,
  color,
}: {
  title: string;
  ariaLabel: string;
  values: number[];
  threshold?: number;
  unit: string;
  color: string;
}) {
  const width = 440;
  const height = 140;
  const maxVal = Math.max(...values, threshold ?? 0, 1) * 1.15;
  const line = buildPolyline(values, width, height, maxVal);
  const latest = values[values.length - 1] ?? 0;

  const thresholdY =
    threshold != null
      ? 14 + (height - 28) - (threshold / Math.max(maxVal, 1)) * (height - 28)
      : null;

  return (
    <div className="min-w-0 rounded-lg border bg-card p-4">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="font-semibold">{title}</span>
        <span className="font-mono font-medium">
          {latest} {unit}
        </span>
      </div>
      <div className="mt-3">
        <svg
          role="img"
          aria-label={ariaLabel}
          viewBox={`0 0 ${width} ${height}`}
          className="h-32 w-full"
        >
          <rect
            x="0"
            y="0"
            width={width}
            height={height}
            rx="8"
            fill="#f7f9f8"
          />
          {thresholdY != null && (
            <>
              <line
                x1="16"
                y1={thresholdY}
                x2={width - 16}
                y2={thresholdY}
                stroke="#b42318"
                strokeDasharray="4 4"
                strokeWidth="1.5"
              />
              <text
                x="20"
                y={Math.max(12, thresholdY - 4)}
                fontSize="10"
                fill="#b42318"
                fontFamily="monospace"
              >
                SLA threshold: {threshold} {unit}
              </text>
            </>
          )}
          {line && (
            <polyline
              fill="none"
              stroke={color}
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              points={line}
            />
          )}
        </svg>
      </div>
    </div>
  );
}

export function TelemetryChartsPanel() {
  const { state, refresh } = usePlatformResource(
    fetchTelemetrySeries,
    "Live telemetry series could not be loaded.",
  );
  const [livePoints, setLivePoints] = useState<Point[] | null>(null);
  const [liveTraces, setLiveTraces] = useState<TraceEntry[] | null>(null);
  const [streaming, setStreaming] = useState(false);
  const [streamError, setStreamError] = useState<string | null>(null);
  const sourceRef = useRef<EventSource | null>(null);

  useEffect(() => {
    return () => {
      sourceRef.current?.close();
      sourceRef.current = null;
    };
  }, []);

  if (state.status === "loading") {
    return <Skeleton className="h-64 w-full" />;
  }
  if (state.status === "unavailable") {
    return (
      <section className="rounded-xl border bg-card p-6 text-xs">
        <div className="flex items-center justify-between gap-4">
          <p className="font-semibold">Live telemetry unavailable</p>
          <Button variant="outline" size="sm" onClick={() => void refresh()}>
            Retry
          </Button>
        </div>
        <p className="mt-2 text-muted-foreground">{state.error.message}</p>
      </section>
    );
  }

  const points = livePoints ?? state.data.points;
  const traces = liveTraces ?? state.data.traces;

  function stopStream() {
    sourceRef.current?.close();
    sourceRef.current = null;
    setStreaming(false);
  }

  function startStream() {
    if (typeof EventSource === "undefined") {
      setStreamError("EventSource is not supported in this browser.");
      return;
    }
    stopStream();
    setStreamError(null);
    setLivePoints([...points]);
    setLiveTraces([...traces]);

    const es = new EventSource(getTelemetryStreamUrl(20, 900));
    sourceRef.current = es;
    setStreaming(true);

    es.addEventListener("telemetry", (event: MessageEvent<string>) => {
      try {
        const parsed = JSON.parse(event.data) as {
          point: Point;
          trace: TraceEntry;
        };
        setLivePoints((prev) => [...(prev ?? points), parsed.point].slice(-18));
        setLiveTraces((prev) =>
          [parsed.trace, ...(prev ?? traces)].slice(0, 12),
        );
      } catch {
        setStreamError("Received malformed SSE telemetry payload.");
      }
    });

    es.onerror = () => {
      es.close();
      sourceRef.current = null;
      setStreaming(false);
    };
  }

  return (
    <section className="rounded-xl border bg-card p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-lg bg-[#edf7f2] text-primary">
            <Activity size={20} aria-hidden="true" />
          </span>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold">
                Live telemetry stream & trace inspector
              </h2>
              <StatusPill status={state.data.source} />
            </div>
            <p className="mt-1 text-xs text-muted-foreground">
              {state.data.disclosure}
            </p>
          </div>
        </div>
        <Button
          variant={streaming ? "outline" : "default"}
          size="sm"
          onClick={() => (streaming ? stopStream() : startStream())}
        >
          {streaming ? <Pause size={14} /> : <Radio size={14} />}
          {streaming ? "Pause stream" : "Stream live (SSE)"}
        </Button>
      </div>

      {streamError && (
        <p className="mt-3 text-xs text-destructive">{streamError}</p>
      )}

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <SvgSeriesChart
          title="Kafka consumer lag over time"
          ariaLabel="Consumer lag time-series SVG chart"
          values={points.map((p) => p.consumer_lag)}
          threshold={points[0]?.lag_threshold ?? 1000}
          unit="records"
          color="#246a55"
        />
        <SvgSeriesChart
          title="Processing throughput"
          ariaLabel="Throughput time-series SVG chart"
          values={points.map((p) => p.throughput_per_sec)}
          unit="events/s"
          color="#335c9c"
        />
      </div>

      <div className="mt-5">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
          OpenTelemetry trace-correlated logs ({traces.length})
        </h3>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b text-muted-foreground">
                <th className="py-2 pr-3 font-medium">Component</th>
                <th className="py-2 pr-3 font-medium">Event</th>
                <th className="py-2 pr-3 font-medium">Level</th>
                <th className="py-2 pr-3 font-medium">Trace ID</th>
                <th className="py-2 font-medium">Duration</th>
              </tr>
            </thead>
            <tbody>
              {traces.slice(0, 6).map((entry) => (
                <tr
                  key={`${entry.trace_id}-${entry.span_id}-${entry.request_id}`}
                  className="border-b last:border-0"
                >
                  <td className="py-2 pr-3 font-mono text-[11px]">
                    {entry.component}
                  </td>
                  <td className="py-2 pr-3 font-mono text-[11px]">
                    {entry.event}
                  </td>
                  <td className="py-2 pr-3">
                    <StatusPill
                      status={entry.level === "WARNING" ? "warning" : "ok"}
                    />
                  </td>
                  <td className="py-2 pr-3 font-mono text-[11px] text-muted-foreground">
                    {entry.trace_id.slice(0, 16)}…
                  </td>
                  <td className="py-2 font-mono text-[11px]">
                    {entry.duration_ms} ms
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
