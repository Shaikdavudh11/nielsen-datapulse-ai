"use client";

import { RefreshCw, ServerCog } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusPill, titleCase } from "@/components/platform-ui";
import { usePlatformResource } from "@/hooks/use-platform-resource";
import { fetchSystemPosture } from "@/lib/api/client";

export function SystemPosturePanel() {
  const { state, refresh } = usePlatformResource(
    fetchSystemPosture,
    "The system posture could not be loaded.",
  );

  if (state.status === "loading") {
    return <Skeleton className="h-56 w-full" />;
  }
  if (state.status === "unavailable") {
    return (
      <section className="rounded-xl border bg-card p-6">
        <div className="flex items-center justify-between gap-4">
          <p className="text-sm font-semibold">Runtime probes unavailable</p>
          <Button variant="outline" size="sm" onClick={() => void refresh()}>
            <RefreshCw size={14} />
            Retry
          </Button>
        </div>
        <p className="mt-2 text-xs text-muted-foreground">
          {state.error.message}
        </p>
      </section>
    );
  }

  const system = state.data;
  return (
    <section className="rounded-xl border bg-card p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-lg bg-[#edf7f2] text-primary">
            <ServerCog size={20} aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold">
                Modular monolith runtime probes
              </h2>
              <StatusPill status={system.live_stack.stack_mode} />
            </div>
            <p className="mt-1 text-xs text-muted-foreground">
              Kafka group {system.kafka_group} · Metrics{" "}
              {system.metrics_enabled ? "enabled" : "disabled"} · OTLP logs{" "}
              {system.otlp_configured ? "configured" : "not configured"} ·
              Receipts {system.live_stack.receipt_count} · ETL jobs{" "}
              {system.live_stack.etl_job_count} · MinIO objects{" "}
              {system.live_stack.object_count}
            </p>
          </div>
        </div>
        <Button variant="outline" size="sm" onClick={() => void refresh()}>
          <RefreshCw size={14} />
          Refresh probes
        </Button>
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        {system.probes.map((probe) => (
          <div key={probe.name} className="rounded-lg border p-4">
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs font-semibold">{titleCase(probe.name)}</p>
              <StatusPill status={probe.status} />
            </div>
            <p className="mt-2 text-xs leading-5 text-muted-foreground">
              {probe.detail}
            </p>
          </div>
        ))}
      </div>

      <div className="mt-4 border-t pt-4 text-xs text-muted-foreground">
        Allowed CORS origins:{" "}
        <span className="font-mono">{system.cors_origins.join(", ")}</span>
      </div>
    </section>
  );
}
