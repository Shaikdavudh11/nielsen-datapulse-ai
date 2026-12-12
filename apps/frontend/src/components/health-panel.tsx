"use client";

import Link from "next/link";
import {
  Activity,
  ArrowUpRight,
  Check,
  RefreshCw,
  WifiOff,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useHealth } from "@/hooks/use-health";
import { cn } from "@/lib/utils";

function displayTime(value: string) {
  return new Intl.DateTimeFormat(undefined, {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    timeZoneName: "short",
  }).format(new Date(value));
}

export function HealthPanel({ detailed = false }: { detailed?: boolean }) {
  const { state, refresh } = useHealth();
  const healthy = state.status === "healthy";
  const unavailable = state.status === "unavailable";
  return (
    <section
      aria-label="Application connection"
      className="rounded-xl border bg-card p-6"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-center gap-3">
          <span
            className={cn(
              "flex size-10 shrink-0 items-center justify-center rounded-lg",
              healthy
                ? "bg-[#e9f4ed] text-primary"
                : unavailable
                  ? "bg-[#fff0ed] text-destructive"
                  : "bg-muted text-muted-foreground",
            )}
          >
            {healthy ? (
              <Check size={21} aria-hidden="true" />
            ) : unavailable ? (
              <WifiOff size={20} aria-hidden="true" />
            ) : (
              <Activity size={20} aria-hidden="true" />
            )}
          </span>
          <div>
            <h2 className="text-sm font-semibold">Application connection</h2>
            <p
              role="status"
              aria-label="Application connection status"
              aria-live="polite"
              aria-atomic="true"
              className={cn(
                "mt-1 text-xs",
                healthy
                  ? "text-primary"
                  : unavailable
                    ? "text-destructive"
                    : "text-muted-foreground",
              )}
            >
              {healthy
                ? "Connected"
                : unavailable
                  ? "Unavailable"
                  : "Checking connection…"}
            </p>
          </div>
        </div>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Refresh application status"
          disabled={state.status === "checking"}
          onClick={() => void refresh()}
        >
          <RefreshCw
            size={16}
            aria-hidden="true"
            className={cn(state.status === "checking" && "animate-spin")}
          />
        </Button>
      </div>
      {state.status === "checking" && (
        <div className="mt-5 space-y-2" aria-hidden="true">
          <Skeleton className="h-4 w-4/5" />
          <Skeleton className="h-4 w-3/5" />
        </div>
      )}
      {state.status === "healthy" && (
        <div className="mt-5">
          <p className="text-sm leading-relaxed text-muted-foreground">
            The application is ready to respond.
          </p>
          <p className="mt-3 text-xs text-muted-foreground">
            Checked{" "}
            <time dateTime={state.result.health.checked_at}>
              {displayTime(state.result.health.checked_at)}
            </time>
          </p>
          {detailed && (
            <dl className="mt-6 grid gap-5 border-t pt-5 sm:grid-cols-3">
              {[
                { label: "Service", value: state.result.health.service },
                {
                  label: "Environment",
                  value: state.result.health.environment,
                },
                { label: "Version", value: state.result.health.version },
              ].map(({ label, value }) => (
                <div key={label}>
                  <dt className="text-xs text-muted-foreground">{label}</dt>
                  <dd className="mt-1.5 text-sm font-medium">{value}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      )}
      {state.status === "unavailable" && (
        <div className="mt-5">
          <p className="text-sm leading-relaxed text-muted-foreground">
            {state.error.message}
          </p>
          <p className="mt-3 text-xs text-muted-foreground">
            Last attempt{" "}
            <time dateTime={state.attemptedAt}>
              {displayTime(state.attemptedAt)}
            </time>
          </p>
          <Button
            variant="outline"
            className="mt-4"
            onClick={() => void refresh()}
          >
            Try again
          </Button>
          {detailed && (
            <p className="mt-4 break-all font-mono text-[11px] leading-5 text-muted-foreground">
              Request reference: {state.error.requestId}
            </p>
          )}
        </div>
      )}
      {detailed ? (
        <p className="mt-5 border-t pt-4 text-xs leading-5 text-muted-foreground">
          Checks refresh every 30 seconds while this page is visible. This
          status covers the application only.
        </p>
      ) : (
        <Link
          href="/system"
          className="mt-5 inline-flex items-center gap-2 text-sm font-medium text-primary"
        >
          View system status
          <ArrowUpRight size={15} aria-hidden="true" />
        </Link>
      )}
    </section>
  );
}
