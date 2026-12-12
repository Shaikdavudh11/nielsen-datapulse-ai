"use client";

import Link from "next/link";
import {
  AlertTriangle,
  ArrowUpRight,
  BarChart3,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  Gauge,
  GitBranch,
  ShieldCheck,
  Siren,
} from "lucide-react";
import {
  LoadingWorkspace,
  MetricTile,
  StatusPill,
  UnavailableWorkspace,
  WorkspaceHeader,
  formatPercent,
  formatSeconds,
  titleCase,
} from "@/components/platform-ui";
import { usePlatformOverview } from "@/hooks/use-platform-overview";
import type { PlatformOverviewResponse } from "@/lib/api/client";
import { cn } from "@/lib/utils";

type Overview = PlatformOverviewResponse;
type RuleResult = Overview["pipeline"]["rule_results"][number];
type RemediationScenario = Overview["remediation"][number];
type Capability = Overview["capabilities"][number];

function CapabilityGrid({ capabilities }: { capabilities: Capability[] }) {
  return (
    <section aria-labelledby="capabilities-title" className="space-y-4">
      <div className="flex items-center justify-between gap-4">
        <h2 id="capabilities-title" className="text-sm font-semibold">
          Implemented platform modules
        </h2>
        <span className="text-xs text-muted-foreground">
          {capabilities.length} workspaces
        </span>
      </div>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {capabilities.map((capability) => (
          <Link
            key={capability.key}
            href={capability.route}
            className="group flex min-h-36 flex-col justify-between rounded-lg border bg-card p-4 transition-colors hover:border-primary/50 hover:bg-accent/30"
          >
            <div>
              <div className="flex items-start justify-between gap-3">
                <h3 className="text-sm font-semibold group-hover:text-primary">
                  {capability.label}
                </h3>
                <StatusPill status={capability.status} />
              </div>
              <p className="mt-3 text-xs leading-5 text-muted-foreground">
                {capability.detail}
              </p>
            </div>
            <span className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-primary">
              Open workspace
              <ArrowUpRight size={13} aria-hidden="true" />
            </span>
          </Link>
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
      <div className="min-w-0 rounded-lg border bg-card p-5">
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
          <div className="flex items-center gap-3">
            <StatusPill status={pipeline.status} />
            <Link
              href="/pipelines"
              className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
            >
              Simulate ETL & rules
              <ArrowUpRight size={13} aria-hidden="true" />
            </Link>
          </div>
        </div>
        <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <MetricTile
            label="Consumer lag"
            value={pipeline.consumer_lag ?? "Unknown"}
            detail="records behind"
          />
          <MetricTile
            label="Freshness"
            value={formatSeconds(pipeline.freshness_seconds)}
            detail="latest processed age"
          />
          <MetricTile
            label="Completeness"
            value={
              pipeline.completeness == null
                ? "Unknown"
                : formatPercent(pipeline.completeness)
            }
            detail="dataset window"
          />
          <MetricTile
            label="Stored records"
            value={pipeline.stored_in_window ?? "Unknown"}
            detail="current window"
          />
        </div>
      </div>
      <div className="min-w-0 rounded-lg border bg-card p-5">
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
          <MetricTile label="Open" value={overview.incidents.open_count} />
          <MetricTile
            label="Critical"
            value={overview.incidents.critical_count}
          />
          <MetricTile
            label="Warning"
            value={overview.incidents.warning_count}
          />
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
        <div className="flex flex-wrap items-center justify-between gap-3">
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
          <Link
            href="/investigations"
            className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
          >
            Open RCA & AI Orchestrator
            <ArrowUpRight size={13} aria-hidden="true" />
          </Link>
        </div>
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          <div>
            <p className="text-xs font-medium text-muted-foreground">
              Leading cause hypothesis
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
  return (
    <article className="rounded-lg border bg-card p-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h3 className="text-sm font-semibold">{scenario.name}</h3>
          <p className="mt-1 text-xs text-muted-foreground">
            {titleCase(scenario.action)} on {scenario.target}
          </p>
        </div>
        <StatusPill status={scenario.state} />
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
        <div className="mt-4 grid gap-2 sm:grid-cols-2">
          {scenario.checks.map((check) => (
            <div
              key={check.name}
              className="flex items-center justify-between gap-2 rounded-md border px-3 py-2 text-xs"
            >
              <span className="truncate">{titleCase(check.name)}</span>
              <span
                className={
                  check.status === "healthy"
                    ? "font-medium text-primary"
                    : "font-medium text-destructive"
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
        <div className="flex flex-wrap items-center justify-between gap-3">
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
          <Link
            href="/reports"
            className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
          >
            Inspect & export reports
            <ArrowUpRight size={13} aria-hidden="true" />
          </Link>
        </div>
        <div className="mt-5 grid gap-2 sm:grid-cols-2">
          {overview.reports.report_titles.map((title) => (
            <div
              key={title}
              className="flex items-center gap-2 rounded-md border px-3 py-2 text-xs font-medium"
            >
              <ClipboardCheck size={14} className="shrink-0 text-primary" />
              <span className="truncate">{title}</span>
            </div>
          ))}
        </div>
      </div>
      <div className="rounded-lg border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex size-10 items-center justify-center rounded-lg bg-[#f0f5ff] text-[#335c9c]">
              <Gauge size={20} aria-hidden="true" />
            </span>
            <div>
              <h2 className="text-sm font-semibold">FinOps intelligence</h2>
              <p className="mt-1 text-xs text-muted-foreground">
                {overview.reports.simulated_finops
                  ? "Simulated estimates (actual_bill = false)"
                  : "Observed cost source"}
              </p>
            </div>
          </div>
          <Link
            href="/reports"
            className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
          >
            View cost findings
            <ArrowUpRight size={13} aria-hidden="true" />
          </Link>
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
              All {evaluation.scenario_count} repeatable synthetic failure
              scenarios
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <StatusPill status="simulated" />
          <Link
            href="/evaluations"
            className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
          >
            Inspect all {evaluation.scenario_count} scenarios
            <ArrowUpRight size={13} aria-hidden="true" />
          </Link>
        </div>
      </div>
      <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <MetricTile label="Scenarios" value={evaluation.scenario_count} />
        <MetricTile label="Detected" value={evaluation.detected_count} />
        <MetricTile
          label="Diagnosis"
          value={formatPercent(evaluation.diagnosis_accuracy_rate)}
        />
        <MetricTile
          label="Impact accuracy"
          value={formatPercent(evaluation.downstream_impact_accuracy_rate)}
        />
        <MetricTile
          label="False positives"
          value={evaluation.false_positives_total}
        />
      </div>
      <div className="mt-5 flex flex-wrap gap-2">
        {evaluation.scenarios.map((scenario) => (
          <Link
            key={scenario}
            href="/evaluations"
            className="rounded-md border px-2 py-1 text-[11px] text-muted-foreground transition-colors hover:border-primary/50 hover:text-foreground"
          >
            {scenario}
          </Link>
        ))}
      </div>
    </section>
  );
}

export function PlatformDashboard() {
  const { state, refresh } = usePlatformOverview();
  if (state.status === "loading") {
    return <LoadingWorkspace label="Loading platform overview" />;
  }
  if (state.status === "unavailable") {
    return (
      <UnavailableWorkspace
        title="Platform overview unavailable"
        error={state.error}
        onRetry={() => void refresh()}
      />
    );
  }

  const { overview } = state;
  return (
    <div className="space-y-7">
      <WorkspaceHeader
        eyebrow="Your reliability workspace"
        title="DataOps control plane"
        description={overview.disclosure}
        onRefresh={() => void refresh()}
      />

      <CapabilityGrid capabilities={[...overview.capabilities]} />
      <PipelineSection overview={overview} />
      <IncidentSection overview={overview} />

      <section aria-labelledby="remediation-title" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex size-10 items-center justify-center rounded-lg bg-[#edf7f2] text-primary">
              <ShieldCheck size={20} aria-hidden="true" />
            </span>
            <div>
              <h2 id="remediation-title" className="text-sm font-semibold">
                Controlled remediation
              </h2>
              <p className="mt-1 text-xs text-muted-foreground">
                Successful, blocked, and unsuccessful recovery paths across all
                6 checks
              </p>
            </div>
          </div>
          <Link
            href="/recovery"
            className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
          >
            Open policy simulator
            <ArrowUpRight size={13} aria-hidden="true" />
          </Link>
        </div>
        <div className="grid gap-4 xl:grid-cols-2">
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
          <p className="break-all text-sm font-semibold">
            API request verified with correlation ID {state.requestId}
          </p>
        </div>
      </section>
    </div>
  );
}
