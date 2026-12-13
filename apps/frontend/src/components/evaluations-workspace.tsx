"use client";

import { useState } from "react";
import { AlertTriangle, Download, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  MetricTile,
  StatusPill,
  WorkspaceHeader,
  downloadTextFile,
  formatPercent,
  titleCase,
} from "@/components/platform-ui";
import {
  ApiError,
  fetchFailureEvaluation,
  fetchFailureEvaluationMarkdown,
  type EvaluationReport,
} from "@/lib/api/client";
import { cn } from "@/lib/utils";

type FilterMode = "all" | "remediated" | "verified";

export function EvaluationsWorkspace() {
  const [report, setReport] = useState<EvaluationReport | null>(null);
  const [running, setRunning] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [selectedName, setSelectedName] = useState<string | null>(null);
  const [filter, setFilter] = useState<FilterMode>("all");
  const [exporting, setExporting] = useState(false);

  async function handleRunEvaluation() {
    setRunning(true);
    setErrorMsg(null);
    try {
      const response = await fetchFailureEvaluation();
      setReport(response.data);
    } catch (error) {
      setErrorMsg(
        error instanceof ApiError
          ? error.message
          : "The failure evaluation report could not be loaded.",
      );
    } finally {
      setRunning(false);
    }
  }

  if (!report) {
    return (
      <div className="space-y-7">
        <WorkspaceHeader
          eyebrow="Repeatable Failure Simulations (All 15 Scenarios)"
          title="Failure testing & evaluation"
          description="Select a filter or click Run 15-scenario evaluation to execute all synthetic failure and recovery benchmarks against the modular monolith."
          onRefresh={() => {
            setReport(null);
            setErrorMsg(null);
          }}
          actions={
            <Button
              disabled={running}
              onClick={() => void handleRunEvaluation()}
            >
              <Play size={14} />
              {running ? "Running evaluation…" : "Run 15-scenario evaluation"}
            </Button>
          }
        />

        {errorMsg && (
          <p className="rounded-lg border border-[#f3c6bd] bg-[#fff1ed] px-4 py-3 text-xs text-destructive">
            {errorMsg}
          </p>
        )}

        <section className="rounded-xl border border-dashed bg-card p-8 text-center">
          <AlertTriangle
            size={24}
            className="mx-auto text-primary"
            aria-hidden="true"
          />
          <h2 className="mt-3 text-sm font-semibold">
            Failure evaluation suite is ready
          </h2>
          <p className="mx-auto mt-1 max-w-xl text-xs text-muted-foreground">
            Click <strong>Run 15-scenario evaluation</strong> to execute all
            deterministic failure, RCA, downstream impact, and recovery
            verification benchmarks.
          </p>
          <Button
            className="mt-4"
            disabled={running}
            onClick={() => void handleRunEvaluation()}
          >
            <Play size={14} />
            {running ? "Running evaluation…" : "Run 15-scenario evaluation"}
          </Button>
        </section>
      </div>
    );
  }

  const filtered = report.scenarios.filter((scenario) => {
    if (filter === "remediated") {
      return scenario.measurement.remediation_success !== null;
    }
    if (filter === "verified") {
      return scenario.measurement.recovery_verified;
    }
    return true;
  });
  const active =
    filtered.find((s) => s.name === selectedName) ??
    filtered[0] ??
    report.scenarios[0];

  async function handleExportMarkdown() {
    setExporting(true);
    try {
      const response = await fetchFailureEvaluationMarkdown();
      downloadTextFile(
        "datapulse-failure-evaluation.md",
        response.data.content,
        "text/markdown",
      );
    } finally {
      setExporting(false);
    }
  }

  return (
    <div className="space-y-7">
      <WorkspaceHeader
        eyebrow="Repeatable Failure Simulations (All 15 Scenarios)"
        title="Failure testing & evaluation"
        description={report.measurement_basis}
        onRefresh={() => {
          setReport(null);
          setSelectedName(null);
        }}
        actions={
          <>
            <Button
              variant="outline"
              disabled={exporting}
              onClick={() => void handleExportMarkdown()}
            >
              <Download size={14} />
              {exporting ? "Exporting…" : "Export Markdown"}
            </Button>
            <Button
              variant="outline"
              onClick={() =>
                downloadTextFile(
                  "datapulse-failure-evaluation.json",
                  JSON.stringify(report, null, 2),
                  "application/json",
                )
              }
            >
              <Download size={14} />
              Export JSON
            </Button>
          </>
        }
      />

      <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <MetricTile
          label="Scenarios"
          value={report.summary.scenario_count}
          detail="All 15 implemented"
        />
        <MetricTile
          label="Detected"
          value={report.summary.detected_count}
          detail="Rule or RCA signals"
        />
        <MetricTile
          label="Diagnosis accuracy"
          value={formatPercent(Number(report.summary.diagnosis_accuracy_rate))}
          detail="Expected mechanism match"
        />
        <MetricTile
          label="Impact accuracy"
          value={formatPercent(
            Number(report.summary.downstream_impact_accuracy_rate),
          )}
          detail="Dependency traversal"
        />
        <MetricTile
          label="Recovery verified"
          value={report.summary.recovery_verified_count}
          detail="Post-action health checks"
        />
        <MetricTile
          label="False positives"
          value={report.summary.false_positives_total}
          detail="Healthy rules breached"
        />
      </section>

      <section className="rounded-lg border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-semibold">
            Scenario matrix ({filtered.length} shown)
          </h2>
          <div className="flex flex-wrap gap-2 text-xs">
            {(
              [
                { id: "all", label: "All 15 scenarios" },
                { id: "remediated", label: "Remediation tested" },
                { id: "verified", label: "Recovery verified" },
              ] as const
            ).map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setFilter(item.id)}
                className={cn(
                  "rounded-md border px-3 py-1.5 font-medium transition-colors",
                  filter === item.id
                    ? "border-primary bg-[#edf7f2] text-primary"
                    : "hover:bg-muted/60",
                )}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b text-muted-foreground">
                <th className="py-2 pr-3 font-medium">Scenario</th>
                <th className="py-2 pr-3 font-medium">Detection (s)</th>
                <th className="py-2 pr-3 font-medium">Investigation (s)</th>
                <th className="py-2 pr-3 font-medium">Diagnosis</th>
                <th className="py-2 pr-3 font-medium">Impact</th>
                <th className="py-2 pr-3 font-medium">Remediation</th>
                <th className="py-2 pr-3 font-medium">Recovery</th>
                <th className="py-2 font-medium">False +</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((scenario) => {
                const m = scenario.measurement;
                const isSelected = active?.name === scenario.name;
                return (
                  <tr
                    key={scenario.name}
                    onClick={() => setSelectedName(scenario.name)}
                    className={cn(
                      "cursor-pointer border-b last:border-0 transition-colors hover:bg-muted/40",
                      isSelected && "bg-[#edf7f2]/70",
                    )}
                  >
                    <td className="py-2.5 pr-3 font-semibold">
                      {scenario.title}
                    </td>
                    <td className="py-2.5 pr-3">{m.detection_time_seconds}s</td>
                    <td className="py-2.5 pr-3">
                      {m.investigation_time_seconds}s
                    </td>
                    <td className="py-2.5 pr-3">
                      {formatPercent(m.diagnosis_accuracy)}
                    </td>
                    <td className="py-2.5 pr-3">
                      {formatPercent(m.downstream_impact_accuracy)}
                    </td>
                    <td className="py-2.5 pr-3">
                      {m.remediation_success === null
                        ? "N/A"
                        : m.remediation_success
                          ? "Succeeded"
                          : "Failed"}
                    </td>
                    <td className="py-2.5 pr-3">
                      <StatusPill
                        status={
                          m.recovery_verified
                            ? "verified"
                            : m.remediation_success === false
                              ? "failed"
                              : "simulated"
                        }
                      />
                    </td>
                    <td className="py-2.5">{m.false_positives}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {active && (
        <section className="rounded-lg border bg-card p-5">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="font-mono text-xs text-primary">{active.name}</p>
              <h2 className="mt-1 text-base font-semibold">{active.title}</h2>
              <p className="mt-1 text-xs text-muted-foreground">
                Leading mechanism:{" "}
                <strong>
                  {active.measurement.leading_mechanism
                    ? titleCase(active.measurement.leading_mechanism)
                    : "None"}
                </strong>{" "}
                · Assessment: {titleCase(active.analysis.assessment)}
              </p>
            </div>
            <StatusPill status={active.source} />
          </div>

          <div className="mt-5 grid gap-4 lg:grid-cols-2">
            <div className="min-w-0 rounded-lg border p-4">
              <h3 className="text-xs font-semibold">
                Detected vs expected reliability rules
              </h3>
              <div className="mt-3 grid gap-2 sm:grid-cols-2">
                {active.rule_results.map((rule) => (
                  <div
                    key={rule.rule}
                    className="flex items-center justify-between rounded border px-3 py-2 text-xs"
                  >
                    <span className="truncate">{titleCase(rule.rule)}</span>
                    <StatusPill status={rule.status} />
                  </div>
                ))}
              </div>
            </div>

            <div className="min-w-0 space-y-4">
              <div className="rounded-lg border p-4">
                <h3 className="text-xs font-semibold">
                  Downstream impact path (
                  {active.analysis.impact.affected.length} nodes)
                </h3>
                <div className="mt-3 space-y-2">
                  {active.analysis.impact.affected.map((node) => (
                    <div
                      key={node.component}
                      className="flex items-center justify-between rounded border px-3 py-2 text-xs"
                    >
                      <span className="font-medium">{node.component}</span>
                      <StatusPill status={node.state} />
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-lg border p-4">
                <h3 className="text-xs font-semibold">
                  Disclosed simulation limitations
                </h3>
                <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-muted-foreground">
                  {active.limitations.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
