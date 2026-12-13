"use client";

import { useState } from "react";
import { CheckCircle2, Download, Play, Workflow } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  LoadingWorkspace,
  StatusPill,
  UnavailableWorkspace,
  WorkspaceHeader,
  downloadTextFile,
  titleCase,
} from "@/components/platform-ui";
import { usePlatformResource } from "@/hooks/use-platform-resource";
import {
  ApiError,
  fetchInvestigationsWorkspace,
  runPlatformTriage,
  type InvestigateRequest,
  type TriageRunResponse,
} from "@/lib/api/client";
import { cn } from "@/lib/utils";

export function TriageWorkspace() {
  const { state, refresh } = usePlatformResource(
    fetchInvestigationsWorkspace,
    "The 5-stage triage workspace could not be loaded.",
  );
  const [selectedKey, setSelectedKey] =
    useState<InvestigateRequest["scenario"]>("consumer-oom");
  const [approveTriage, setApproveTriage] = useState(true);
  const [triageRunning, setTriageRunning] = useState(false);
  const [triageResult, setTriageResult] = useState<TriageRunResponse | null>(
    null,
  );
  const [triageError, setTriageError] = useState<string | null>(null);

  if (state.status === "loading") {
    return <LoadingWorkspace label="Loading 5-stage triage workspace" />;
  }
  if (state.status === "unavailable") {
    return (
      <UnavailableWorkspace
        title="5-stage triage unavailable"
        error={state.error}
        onRetry={() => void refresh()}
      />
    );
  }

  const workspace = state.data;
  const activeScenario =
    workspace.scenarios.find((item) => item.key === selectedKey) ??
    workspace.scenarios[0];

  async function handleRunTriage() {
    setTriageRunning(true);
    setTriageError(null);
    try {
      const response = await runPlatformTriage({
        scenario: selectedKey,
        approve_remediation: approveTriage,
      });
      setTriageResult(response.data);
    } catch (error) {
      setTriageError(
        error instanceof ApiError
          ? error.message
          : "End-to-end triage run failed.",
      );
    } finally {
      setTriageRunning(false);
    }
  }

  return (
    <div className="space-y-7">
      <WorkspaceHeader
        eyebrow="Closed-Loop Automated Triage Runner"
        title="5-stage auto-triage"
        description="Select a failure scenario, configure dual-actor approval, and click Start 5-stage triage to run detection, blast-radius RCA, grounded AI investigation, gated remediation, and report generation."
        onRefresh={() => {
          setTriageResult(null);
          void refresh();
        }}
      />

      <section className="rounded-lg border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold">
              1. Select scenario & approval guardrail
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Switching scenarios clears prior results until you click Start
              5-stage triage.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={approveTriage}
                onChange={(event) => {
                  setApproveTriage(event.target.checked);
                  setTriageResult(null);
                }}
              />
              Grant dual-actor approval
            </label>
            <Button
              disabled={triageRunning}
              onClick={() => void handleRunTriage()}
            >
              <Play size={14} />
              {triageRunning ? "Running triage…" : "Start 5-stage triage"}
            </Button>
          </div>
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {workspace.scenarios.map((scenario) => (
            <button
              key={scenario.key}
              type="button"
              onClick={() => {
                setSelectedKey(scenario.key);
                setTriageResult(null);
                setTriageError(null);
              }}
              className={cn(
                "rounded-lg border p-4 text-left transition-colors",
                selectedKey === scenario.key
                  ? "border-primary bg-[#edf7f2]"
                  : "hover:bg-muted/60",
              )}
            >
              <p className="text-xs font-semibold">{scenario.title}</p>
              <p className="mt-2 text-[11px] leading-4 text-muted-foreground">
                {scenario.description}
              </p>
            </button>
          ))}
        </div>

        {triageError && (
          <p className="mt-3 text-xs text-destructive">{triageError}</p>
        )}
      </section>

      {!triageResult ? (
        <section className="rounded-lg border border-dashed bg-card p-8 text-center">
          <Workflow
            size={24}
            className="mx-auto text-primary"
            aria-hidden="true"
          />
          <h2 className="mt-3 text-sm font-semibold">
            Ready to triage: {activeScenario.title}
          </h2>
          <p className="mx-auto mt-1 max-w-xl text-xs text-muted-foreground">
            Click <strong>Start 5-stage triage</strong> above to execute
            deterministic detection, dependency graph RCA, grounded AI
            investigation, remediation checks, and Markdown reporting.
          </p>
        </section>
      ) : (
        <section className="space-y-4 rounded-lg border bg-card p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold">
                5-stage triage execution results
              </h2>
              <p className="mt-1 text-xs text-muted-foreground">
                Remediation:{" "}
                <strong>{titleCase(triageResult.remediation_action)}</strong> on{" "}
                <strong>{triageResult.remediation_target}</strong> (
                {titleCase(triageResult.remediation_state)}) ·{" "}
                {triageResult.recovery_checks.length} recovery checks
              </p>
            </div>
            <Button
              size="sm"
              variant="outline"
              onClick={() =>
                downloadTextFile(
                  `datapulse-triage-${triageResult.scenario}.md`,
                  triageResult.post_incident_markdown,
                  "text/markdown",
                )
              }
            >
              <Download size={14} />
              Export Incident Report (.md)
            </Button>
          </div>

          <div className="grid gap-3 md:grid-cols-5">
            {triageResult.stages.map((stage) => (
              <div
                key={stage.stage}
                className="rounded-lg border bg-muted/20 p-3 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <CheckCircle2
                    size={14}
                    className={
                      stage.status === "completed"
                        ? "text-primary"
                        : "text-[#8a5a12]"
                    }
                  />
                  <StatusPill status={stage.status} />
                </div>
                <p className="mt-2 font-semibold">{stage.title}</p>
                <p className="mt-1 leading-4 text-muted-foreground">
                  {stage.summary}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
