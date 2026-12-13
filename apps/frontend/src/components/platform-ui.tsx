"use client";

import { AlertTriangle, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { ApiError } from "@/lib/api/client";
import { cn } from "@/lib/utils";

export function formatPercent(value: number) {
  return `${Math.round(value * 100)}%`;
}

export function formatSeconds(value: number | null | undefined) {
  if (value == null) return "Unknown";
  if (value < 60) return `${Math.round(value)}s`;
  return `${Math.round(value / 60)}m`;
}

export function titleCase(value: string) {
  return value
    .replaceAll("_", " ")
    .replaceAll("-", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function downloadTextFile(
  filename: string,
  content: string,
  mimeType: string,
) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

const GREEN_STATUSES = new Set([
  "implemented",
  "observed",
  "healthy",
  "verified",
  "completed",
  "live_local_stack",
  "ok",
]);
const AMBER_STATUSES = new Set([
  "guarded",
  "warning",
  "blocked",
  "blocked_needs_approval",
  "blocked_self_approval",
  "partial",
  "retrying",
]);
const RED_STATUSES = new Set([
  "degraded",
  "breached",
  "unhealthy",
  "failed",
  "verification_failed",
  "execution_failed",
  "policy_rejected",
  "unavailable",
  "critical",
]);

export function StatusPill({ status }: { status: string }) {
  const normalized = status.toLowerCase();
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center rounded-md border px-2 py-1 text-[11px] font-medium",
        GREEN_STATUSES.has(normalized)
          ? "border-[#b8dacb] bg-[#edf7f2] text-primary"
          : RED_STATUSES.has(normalized)
            ? "border-[#f3c6bd] bg-[#fff1ed] text-destructive"
            : AMBER_STATUSES.has(normalized)
              ? "border-[#f0d0a7] bg-[#fff8ed] text-[#8a5a12]"
              : "border-[#c8d4e8] bg-[#f0f5ff] text-[#335c9c]",
      )}
    >
      {titleCase(status)}
    </span>
  );
}

export function MetricTile({
  label,
  value,
  detail,
}: {
  label: string;
  value: string | number;
  detail?: string;
}) {
  return (
    <div className="min-w-0 rounded-lg border bg-card p-4">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-2 truncate text-2xl font-semibold tracking-tight">
        {value}
      </p>
      {detail && <p className="mt-1 text-xs text-muted-foreground">{detail}</p>}
    </div>
  );
}

export function WorkspaceHeader({
  eyebrow,
  title,
  description,
  onRefresh,
  actions,
}: {
  eyebrow: string;
  title: string;
  description: string;
  onRefresh?: () => void;
  actions?: React.ReactNode;
}) {
  return (
    <section className="rounded-lg border bg-card p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-3xl">
          <p className="mb-2 text-sm font-medium text-primary">{eyebrow}</p>
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
            {title}
          </h1>
          <p className="mt-3 text-sm leading-6 text-muted-foreground">
            {description}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {actions}
          {onRefresh && (
            <Button variant="outline" onClick={onRefresh}>
              <RefreshCw size={15} />
              Refresh
            </Button>
          )}
        </div>
      </div>
    </section>
  );
}

export function LoadingWorkspace({ label }: { label: string }) {
  return (
    <div className="space-y-6" aria-label={label}>
      <Skeleton className="h-32 w-full" />
      <div className="grid gap-3 md:grid-cols-4">
        {[0, 1, 2, 3].map((item) => (
          <Skeleton key={item} className="h-28 w-full" />
        ))}
      </div>
      <Skeleton className="h-72 w-full" />
    </div>
  );
}

export function UnavailableWorkspace({
  title,
  error,
  onRetry,
}: {
  title: string;
  error: ApiError;
  onRetry: () => void;
}) {
  return (
    <section className="rounded-lg border bg-card p-6">
      <div className="flex items-start gap-4">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-[#fff1ed] text-destructive">
          <AlertTriangle size={20} aria-hidden="true" />
        </span>
        <div>
          <h2 className="text-sm font-semibold">{title}</h2>
          <p className="mt-2 text-sm text-muted-foreground">{error.message}</p>
          <p className="mt-2 font-mono text-[11px] text-muted-foreground">
            Request reference: {error.requestId}
          </p>
          <Button className="mt-4" variant="outline" onClick={onRetry}>
            <RefreshCw size={15} />
            Retry
          </Button>
        </div>
      </div>
    </section>
  );
}
