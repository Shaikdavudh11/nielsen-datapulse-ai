"use client";

import { useEffect, useRef, useState } from "react";
import { Activity, Pause, Play, Radio } from "lucide-react";
import { Button } from "@/components/ui/button";
import { StatusPill, WorkspaceHeader } from "@/components/platform-ui";
import {
  ApiError,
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
  const polyline = buildPolyline(values, width, height, maxVal);
  const latest = values.length > 0 ? values[values.length - 1] : 0;
  const thresholdY =
    threshold !== undefined
      ? 14 +
        (height - 28) -
        (Math.min(threshold, maxVal) / maxVal) * (height - 28)
      : null;

  return (
    <div className="min-w-0 rounded-lg border bg-card p-4">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-semibold">{title}</p>
        <span className="font-mono text-xs text-muted-foreground">
          {latest} {unit}
        </span>
      </div>
      <svg
        role="img"
        aria-label={ariaLabel}
        viewBox={`0 0 ${width} ${height}`}
        className="mt-2 h-32 w-full rounded bg-muted/20"
      >
        {thresholdY !== null && (
          <line
            x1={16}
            y1={thresholdY}
            x2={width - 16}
            y2={thresholdY}
            stroke="#c26d1f"
            strokeDasharray="4 4"
            strokeWidth={1.2}
          />
        )}
        {polyline && (
          <polyline
            fill="none"
            stroke={color}
            strokeWidth={2.5}
            strokeLinecap="round"
            strokeLinejoin="round"
            points={polyline}
          />
        )}
      </svg>
      {threshold !== undefined && (
        <p className="mt-1.5 text-[11px] text-muted-foreground">
          Dashed threshold: {threshold} {unit}
        </p>
      )}
    </div>
  );
}

export function TelemetryChartsPanel() {
  const [started, setStarted] = useState(false);
  const [loading, setLoading] = useState(false);
  const [livePoints, setLivePoints] = useState<Point[]>([]);
  const [liveTraces, setLiveTraces] = useState<TraceEntry[]>([]);
  const [disclosure, setDisclosure] = useState<string>("");
  const [streaming, setStreaming] = useState(false);
  const [streamError, setStreamError] = useState<string | null>(null);
  const sourceRef = useRef<EventSource | null>(null);

  useEffect(() => {
    return () => {
      sourceRef.current?.close();
      sourceRef.current = null;
    };
  }, []);

  function stopStream() {
    sourceRef.current?.close();
    sourceRef.current = null;
    setStreaming(false);
  }

  async function startTelemetry() {
    stopStream();
    setLoading(true);
    setStreamError(null);
    try {
      const response = await fetchTelemetrySeries();
      setLivePoints([...response.data.points]);
      setLiveTraces([...response.data.traces]);
      setDisclosure(response.data.disclosure);
      setStarted(true);

      if (typeof EventSource !== "undefined") {
        const es = new EventSource(getTelemetryStreamUrl(20, 900));
        sourceRef.current = es;
        setStreaming(true);

        es.addEventListener("telemetry", (event: MessageEvent<string>) => {
          try {
            const parsed = JSON.parse(event.data) as {
              point: Point;
              trace: TraceEntry;
            };
            setLivePoints((prev) => [...prev, parsed.point].slice(-18));
            setLiveTraces((prev) => [parsed.trace, ...prev].slice(0, 12));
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
    } catch (error) {
      setStreamError(
        error instanceof ApiError
          ? error.message
          : "Live telemetry could not be started.",
      );
    } finally {
      setLoading(false);
    }
  }

  function resetTelemetry() {
    stopStream();
    setStarted(false);
    setLivePoints([]);
    setLiveTraces([]);
    setStreamError(null);
  }

  return (
    <div className="space-y-7">
      <WorkspaceHeader
        eyebrow="Real-Time Server-Sent Events & OpenTelemetry"
        title="Live telemetry & trace inspector"
        description="Click Start live telemetry to open a bounded Server-Sent Events stream and inspect real-time consumer lag, throughput, freshness charts, and correlated OpenTelemetry spans."
        onRefresh={resetTelemetry}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {streaming ? (
              <Button variant="outline" onClick={stopStream}>
                <Pause size={14} />
                Pause SSE stream
              </Button>
            ) : (
              <Button disabled={loading} onClick={() => void startTelemetry()}>
                {started ? <Radio size={14} /> : <Play size={14} />}
                {loading
                  ? "Starting telemetry…"
                  : started
                    ? "Resume live SSE stream"
                    : "Start live telemetry"}
              </Button>
            )}
          </div>
        }
      />

      {streamError && (
        <p className="rounded-lg border border-[#f3c6bd] bg-[#fff1ed] px-4 py-3 text-xs text-destructive">
          {streamError}
        </p>
      )}

      {!started ? (
        <section className="rounded-xl border border-dashed bg-card p-8 text-center">
          <Activity
            size={26}
            className="mx-auto text-primary"
            aria-hidden="true"
          />
          <h2 className="mt-3 text-sm font-semibold">
            Telemetry stream is idle
          </h2>
          <p className="mx-auto mt-1 max-w-xl text-xs text-muted-foreground">
            No background telemetry stream runs until you start it. Click{" "}
            <strong>Start live telemetry</strong> to connect to{" "}
            <code>/api/v1/platform/telemetry/stream</code> and render real-time
            SVG charts and OTel trace spans.
          </p>
          <Button
            className="mt-4"
            disabled={loading}
            onClick={() => void startTelemetry()}
          >
            <Play size={14} />
            Start live telemetry
          </Button>
        </section>
      ) : (
        <section className="rounded-xl border bg-card p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold">
                Real-time SVG telemetry trends
              </h2>
              <StatusPill status={streaming ? "ok" : "simulated"} />
            </div>
            {disclosure && (
              <p className="text-xs text-muted-foreground">{disclosure}</p>
            )}
          </div>

          <div className="mt-5 grid gap-4 lg:grid-cols-3">
            <SvgSeriesChart
              title="Consumer lag"
              ariaLabel="Consumer lag trend chart"
              values={livePoints.map((p) => p.consumer_lag)}
              threshold={livePoints[0]?.lag_threshold ?? 1000}
              unit="msgs"
              color="#1c644d"
            />
            <SvgSeriesChart
              title="Processing throughput"
              ariaLabel="Processing throughput trend chart"
              values={livePoints.map((p) => p.throughput_per_sec)}
              unit="ev/s"
              color="#335c9c"
            />
            <SvgSeriesChart
              title="Pipeline freshness"
              ariaLabel="Pipeline freshness trend chart"
              values={livePoints.map((p) => p.freshness_seconds)}
              threshold={livePoints[0]?.freshness_threshold ?? 300}
              unit="s"
              color="#8a5a12"
            />
          </div>

          <div className="mt-5 rounded-lg border p-4">
            <h3 className="text-xs font-semibold">
              OpenTelemetry trace-correlated spans ({liveTraces.length})
            </h3>
            <div className="mt-2 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b text-muted-foreground">
                    <th className="py-1.5 pr-3 font-medium">Component</th>
                    <th className="py-1.5 pr-3 font-medium">Trace ID</th>
                    <th className="py-1.5 pr-3 font-medium">Span ID</th>
                    <th className="py-1.5 pr-3 font-medium">Duration</th>
                    <th className="py-1.5 font-medium">Level</th>
                  </tr>
                </thead>
                <tbody>
                  {liveTraces.slice(0, 8).map((trace, idx) => (
                    <tr
                      key={`${trace.span_id}-${idx}`}
                      className="border-b last:border-0"
                    >
                      <td className="py-1.5 pr-3 font-medium">
                        {trace.component}
                      </td>
                      <td className="py-1.5 pr-3 font-mono text-[11px]">
                        {trace.trace_id.slice(0, 16)}…
                      </td>
                      <td className="py-1.5 pr-3 font-mono text-[11px]">
                        {trace.span_id}
                      </td>
                      <td className="py-1.5 pr-3 font-mono text-[11px]">
                        {trace.duration_ms} ms
                      </td>
                      <td className="py-1.5">
                        <StatusPill
                          status={
                            trace.level === "ERROR"
                              ? "critical"
                              : trace.level === "WARNING"
                                ? "warning"
                                : "ok"
                          }
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
