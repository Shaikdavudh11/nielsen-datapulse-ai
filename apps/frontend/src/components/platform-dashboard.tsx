"use client";

import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  Gauge,
  GitBranch,
  RefreshCw,
  ShieldCheck,
  Siren,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { usePlatformOverview } from "@/hooks/use-platform-overview";
import type { PlatformOverviewResponse } from "@/lib/api/client";
import { cn } from "@/lib/utils";

type Overview = PlatformOverviewResponse;
type RuleResult = Overview["pipeline"]["rule_results"][number];
type RemediationScenario = Overview["remediation"][number];
type Capability = Overview["capabilities"][number];

function formatPercent(value: number) {
  return `${Math.round(value * 100)}%`;
}

function formatSeconds(value: number | null | undefined) {
  if (value == null) return "Unknown";
  if (value < 60) return `${Math.round(value)}s`;
  return `${Math.round(value / 60)}m`;
}

function titleCase(value: string) {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function StatusPill({
  status,
}: {
  status: "implemented" | "guarded" | "simulated" | "observed" | string;
}) {
  return (
    <span
      className={cn(
        "rounded-md border px-2 py-1 text-[11px] font-medium",
        status === "implemented" || status === "observed"
          ? "border-[#b8dacb] bg-[#edf7f2] text-primary"
          : status === "guarded"
            ? "border-[#f0d0a7] bg-[#fff8ed] text-[#8a5a12]"
            : "border-[#c8d4e8] bg-[#f0f5ff] text-[#335c9c]",
      )}
    >
      {titleCase(status)}
    </span>
  );
}

function Metric({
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

function CapabilityGrid({ capabilities }: { capabilities: Capability[] }) {
  return (
    <section aria-labelledby="capabilities-title" className="space-y-4">
      <div className="flex items-center justify-between gap-4">
        <h2 id="capabilities-title" className="text-sm font-semibold">
          Implemented platform capabilities
        </h2>
        <span className="text-xs text-muted-foreground">
          {capabilities.length} modules
        </span>
      </div>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {capabilities.map((capability) => (
          <article
            key={capability.key}
            className="min-h-36 rounded-lg border bg-card p-4"
          >
            <div className="flex items-start justify-between gap-3">
              <h3 className="text-sm font-semibold">{capability.label}</h3>
              <StatusPill status={capability.status} />
            </div>
            <p className="mt-3 text-xs leading-5 text-muted-foreground">
              {capability.detail}
            </p>
          </article>
        ))}
      </div>
    </section>
  );
}

function RuleList({ rules }: { rules: RuleResult[] }) {
  return (
    <div className="space-y-2">
      {rules.map((rule) => (
        <div
          key={rule.rule}
          className="flex items-center justify-between gap-3 rounded-lg border px-3 py-2"
        >
          <span className="truncate text-xs font-medium">
            {titleCase(rule.rule)}
          </span>
          <span
            className={cn(
              "rounded px-2 py-1 text-[11px]",
              rule.status === "breached"
                ? "bg-[#fff1ed] text-destructive"
                : rule.status === "unknown"
                  ? "bg-muted text-muted-foreground"
                  : "bg-[#edf7f2] text-primary",
            )}
          >
            {titleCase(rule.status)}
          </span>
        </div>
      ))}
    </div>
  );
}

function PipelineSection({ overview }: { overview: Overview }) {
  const { pipeline } = overview;
  return (
    <section
      aria-labelledby="pipeline-title"
      className="grid gap-4 xl:grid-cols-[1fr_360px]"
    >
      <div className="rounded-lg border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex size-10 items-center justify-center rounded-lg bg-[#edf7f2] text-primary">
              <GitBranch size={20} aria-hidden="true" />
            </span>
            <div>
              <h2 id="pipeline-title" className="text-sm font-semibold">
                Pipeline health
              </h2>
              <p className="mt-1 text-xs text-muted-foreground">
                Group {pipeline.group}
              </p>
            </div>
          </div>
          <StatusPill status={pipeline.status} />
        </div>
        <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Metric
            label="Consumer lag"
            value={pipeline.consumer_lag ?? "Unknown"}
            detail="records behind"
          />
          <Metric
            label="Freshness"
            value={formatSeconds(pipeline.freshness_seconds)}
            detail="latest processed age"
          />
          <Metric
            label="Completeness"
            value={
              pipeline.completeness == null
                ? "Unknown"
                : formatPercent(pipeline.completeness)
            }
            detail="dataset window"
          />
          <Metric
            label="Stored records"
            value={pipeline.stored_in_window ?? "Unknown"}
            detail="current window"
          />
        </div>
      </div>
      <div className="rounded-lg border bg-card p-5">
        <h3 className="mb-4 text-sm font-semibold">Reliability rules</h3>
        <RuleList rules={pipeline.rule_results} />
      </div>
    </section>
  );
}

function IncidentSection({ overview }: { overview: Overview }) {
  const cause = overview.incidents.analysis.ranked_causes[0];
  return (
    <section className="grid gap-4 lg:grid-cols-[360px_1fr]">
      <div className="rounded-lg border bg-card p-5">
        <div className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-lg bg-[#fff1ed] text-destructive">
            <Siren size={20} aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-sm font-semibold">Incident detection</h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Evidence-backed open conditions
            </p>
          </div>
        </div>
        <div className="mt-5 grid grid-cols-3 gap-3">
          <Metric label="Open" value={overview.incidents.open_count} />
          <Metric label="Critical" value={overview.incidents.critical_count} />
          <Metric label="Warning" value={overview.incidents.warning_count} />
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          {overview.incidents.rules.map((rule) => (
            <span
              key={rule}
              className="rounded-md bg-muted px-2 py-1 text-[11px] text-muted-foreground"
            >
              {titleCase(rule)}
            </span>
          ))}
        </div>
      </div>
      <div className="rounded-lg border bg-card p-5">
        <div className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-lg bg-[#f0f5ff] text-[#335c9c]">
            <BarChart3 size={20} aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-sm font-semibold">
              Root cause and downstream impact
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Assessment: {titleCase(overview.incidents.analysis.assessment)}
            </p>
          </div>
        </div>
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          <div>
            <p className="text-xs font-medium text-muted-foreground">
              Leading cause
            </p>
            <p className="mt-2 text-lg font-semibold">
              {cause ? titleCase(cause.mechanism) : "Undetermined"}
            </p>
            {cause && (
              <p className="mt-1 text-xs text-muted-foreground">
                Score {cause.score} · Probable {cause.probable ? "yes" : "no"}
              </p>
            )}
          </div>
          <div>
            <p className="text-xs font-medium text-muted-foreground">
              Downstream components
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              {overview.incidents.downstream_components.map((component) => (
                <span
                  key={component}
                  className="rounded-md border px-2 py-1 text-xs"
                >
                  {component}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function RemediationCard({ scenario }: { scenario: RemediationScenario }) {
  const verified = scenario.recovery_verified;
  return (
    <article className="rounded-lg border bg-card p-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h3 className="text-sm font-semibold">{scenario.name}</h3>
          <p className="mt-1 text-xs text-muted-foreground">
            {titleCase(scenario.action)} on {scenario.target}
          </p>
        </div>
        <span
          className={cn(
            "rounded-md px-2 py-1 text-[11px] font-medium",
            verified
              ? "bg-[#edf7f2] text-primary"
              : scenario.state === "blocked"
                ? "bg-[#fff8ed] text-[#8a5a12]"
                : "bg-[#fff1ed] text-destructive",
          )}
        >
          {titleCase(scenario.state)}
        </span>
      </div>
      <div className="mt-4 grid grid-cols-3 gap-2 text-xs">
        <span className="rounded-md bg-muted p-2">
          Approval {scenario.requires_approval ? "required" : "not required"}
        </span>
        <span className="rounded-md bg-muted p-2">
          {scenario.disruptive ? "Disruptive" : "Non-disruptive"}
        </span>
        <span className="rounded-md bg-muted p-2">
          API {scenario.api_response_ok ? "accepted" : "not accepted"}
        </span>
      </div>
      <p className="mt-4 text-xs leading-5 text-muted-foreground">
        {scenario.guardrail}
      </p>
      {scenario.checks.length > 0 && (
        <div className="mt-4 grid gap-2">
          {scenario.checks.slice(0, 3).map((check) => (
            <div
              key={check.name}
              className="flex items-center justify-between gap-3 rounded-md border px-3 py-2 text-xs"
            >
              <span>{titleCase(check.name)}</span>
              <span
                className={
                  check.status === "healthy"
                    ? "text-primary"
                    : "text-destructive"
                }
              >
                {titleCase(check.status)}
              </span>
            </div>
          ))}
        </div>
      )}
    </article>
  );
}

function ReportingSection({ overview }: { overview: Overview }) {
  return (
    <section className="grid gap-4 lg:grid-cols-2">
      <div className="rounded-lg border bg-card p-5">
        <div className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-lg bg-[#edf7f2] text-primary">
            <FileText size={20} aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-sm font-semibold">Operational reporting</h2>
            <p className="mt-1 text-xs text-muted-foreground">
              {overview.reports.report_count} exportable reports
            </p>
          </div>
        </div>
        <div className="mt-5 grid gap-2">
          {overview.reports.report_titles.map((title) => (
            <div
              key={title}
              className="flex items-center gap-2 rounded-md border px-3 py-2 text-sm"
            >
              <ClipboardCheck size={15} className="text-primary" />
              {title}
            </div>
          ))}
        </div>
      </div>
      <div className="rounded-lg border bg-card p-5">
        <div className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-lg bg-[#f0f5ff] text-[#335c9c]">
            <Gauge size={20} aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-sm font-semibold">FinOps intelligence</h2>
            <p className="mt-1 text-xs text-muted-foreground">
              {overview.reports.simulated_finops
                ? "Simulated estimates"
                : "Observed cost source"}
            </p>
          </div>
        </div>
        <p className="mt-5 text-sm leading-6 text-muted-foreground">
          {overview.reports.cost_summary}
        </p>
      </div>
    </section>
  );
}

function FailureEvaluationSection({ overview }: { overview: Overview }) {
  const evaluation = overview.failure_evaluation;
  return (
    <section className="rounded-lg border bg-card p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-lg bg-[#fff8ed] text-[#8a5a12]">
            <AlertTriangle size={20} aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-sm font-semibold">Failure evaluation</h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Repeatable simulations, not fabricated live results
            </p>
          </div>
        </div>
        <StatusPill status="simulated" />
      </div>
      <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <Metric label="Scenarios" value={evaluation.scenario_count} />
        <Metric label="Detected" value={evaluation.detected_count} />
        <Metric
          label="Diagnosis"
          value={formatPercent(evaluation.diagnosis_accuracy_rate)}
        />
        <Metric
          label="Impact accuracy"
          value={formatPercent(evaluation.downstream_impact_accuracy_rate)}
        />
        <Metric
          label="False positives"
          value={evaluation.false_positives_total}
        />
      </div>
      <div className="mt-5 flex flex-wrap gap-2">
        {evaluation.scenarios.slice(0, 8).map((scenario) => (
          <span
            key={scenario}
            className="rounded-md border px-2 py-1 text-[11px] text-muted-foreground"
          >
            {scenario}
          </span>
        ))}
      </div>
    </section>
  );
}

function LoadingDashboard() {
  return (
    <div className="space-y-6" aria-label="Loading platform overview">
      <Skeleton className="h-32 w-full" />
      <div className="grid gap-3 md:grid-cols-4">
        {[0, 1, 2, 3].map((item) => (
          <Skeleton key={item} className="h-36 w-full" />
        ))}
      </div>
      <Skeleton className="h-80 w-full" />
    </div>
  );
}

export function PlatformDashboard() {
  const { state, refresh } = usePlatformOverview();
  if (state.status === "loading") return <LoadingDashboard />;
  if (state.status === "unavailable") {
    return (
      <section className="rounded-lg border bg-card p-6">
        <div className="flex items-start gap-4">
          <span className="flex size-10 items-center justify-center rounded-lg bg-[#fff1ed] text-destructive">
            <AlertTriangle size={20} aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-sm font-semibold">
              Platform overview unavailable
            </h2>
            <p className="mt-2 text-sm text-muted-foreground">
              {state.error.message}
            </p>
            <Button
              className="mt-4"
              variant="outline"
              onClick={() => void refresh()}
            >
              <RefreshCw size={15} />
              Retry
            </Button>
          </div>
        </div>
      </section>
    );
  }

  const { overview } = state;
  return (
    <div className="space-y-7">
      <section className="rounded-lg border bg-card p-5">
        <div className="flex flex-wrap items-start justify-between gap-5">
          <div>
            <p className="mb-2 text-sm font-medium text-primary">
              Your reliability workspace
            </p>
            <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
              DataOps control plane
            </h1>
            <p className="mt-3 max-w-3xl text-sm leading-6 text-muted-foreground">
              {overview.disclosure}
            </p>
          </div>
          <Button variant="outline" onClick={() => void refresh()}>
            <RefreshCw size={15} />
            Refresh
          </Button>
        </div>
      </section>

      <CapabilityGrid capabilities={[...overview.capabilities]} />
      <PipelineSection overview={overview} />
      <IncidentSection overview={overview} />

      <section aria-labelledby="remediation-title" className="space-y-4">
        <div className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-lg bg-[#edf7f2] text-primary">
            <ShieldCheck size={20} aria-hidden="true" />
          </span>
          <div>
            <h2 id="remediation-title" className="text-sm font-semibold">
              Controlled remediation
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Successful, blocked, and unsuccessful recovery paths
            </p>
          </div>
        </div>
        <div className="grid gap-4 xl:grid-cols-3">
          {overview.remediation.map((scenario) => (
            <RemediationCard key={scenario.name} scenario={scenario} />
          ))}
        </div>
      </section>

      <ReportingSection overview={overview} />
      <FailureEvaluationSection overview={overview} />

      <section className="rounded-lg border bg-card p-5">
        <div className="flex items-center gap-3">
          <CheckCircle2 size={20} className="text-primary" aria-hidden="true" />
          <p className="text-sm font-semibold">
            API request verified with correlation ID {state.requestId}
          </p>
        </div>
      </section>
    </div>
  );
}
