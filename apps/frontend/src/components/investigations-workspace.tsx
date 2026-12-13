"use client";

import { useState } from "react";
import {
  Bot,
  GitFork,
  Play,
  SearchCheck,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  LoadingWorkspace,
  MetricTile,
  StatusPill,
  UnavailableWorkspace,
  WorkspaceHeader,
  titleCase,
} from "@/components/platform-ui";
import { TopologyMap } from "@/components/topology-map";
import { usePlatformResource } from "@/hooks/use-platform-resource";
import {
  ApiError,
  fetchInvestigationsWorkspace,
  runInvestigation,
  type InvestigateRequest,
  type InvestigateResponse,
} from "@/lib/api/client";
import { cn } from "@/lib/utils";

const QUICK_QUESTIONS = [
  "Why did this ETL job fail and what is the Kubernetes pod status?",
  "Is Kafka consumer lag causing downstream dataset incompleteness?",
  "Which workload restarts or image pull errors correlate with this incident?",
];

export function InvestigationsWorkspace() {
  const { state, refresh } = usePlatformResource(
    fetchInvestigationsWorkspace,
    "The investigations workspace could not be loaded.",
  );
  const [selectedKey, setSelectedKey] =
    useState<InvestigateRequest["scenario"]>("consumer-oom");
  const [analysisStarted, setAnalysisStarted] = useState(false);
  const [question, setQuestion] = useState(QUICK_QUESTIONS[0]);
  const [running, setRunning] = useState(false);
  const [investigationResult, setInvestigationResult] =
    useState<InvestigateResponse | null>(null);
  const [askError, setAskError] = useState<string | null>(null);

  if (state.status === "loading") {
    return <LoadingWorkspace label="Loading investigations workspace" />;
  }
  if (state.status === "unavailable") {
    return (
      <UnavailableWorkspace
        title="Investigations workspace unavailable"
        error={state.error}
        onRetry={() => void refresh()}
      />
    );
  }

  const workspace = state.data;
  const activeScenario =
    workspace.scenarios.find((item) => item.key === selectedKey) ??
    workspace.scenarios[0];
  const analysis = activeScenario.analysis;

  async function handleAsk(customQuestion?: string) {
    const query = (customQuestion ?? question).trim();
    if (!query) return;
    if (customQuestion) setQuestion(customQuestion);
    setRunning(true);
    setAskError(null);
    try {
      const result = await runInvestigation({
        scenario: selectedKey,
        question: query,
      });
      setInvestigationResult(result.data);
    } catch (error) {
      setAskError(
        error instanceof ApiError
          ? error.message
          : "The DataOps Orchestrator request failed.",
      );
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-7">
      <WorkspaceHeader
        eyebrow="Evidence-Grounded AI & Root Cause Analysis"
        title="Investigations & downstream impact"
        description="Explore all four synthetic RCA scenarios across the versioned dependency graph and query the bounded DataOps Orchestrator without invented metrics or arbitrary infrastructure access."
        onRefresh={() => {
          setAnalysisStarted(false);
          setInvestigationResult(null);
          void refresh();
        }}
      />

      <section className="rounded-lg border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold">
              Select incident / RCA scenario
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Choose one of the 4 RCA scenarios and click Run RCA analysis to
              inspect the dependency topology, ranked causes, and AI Q&A.
            </p>
          </div>
          <Button
            onClick={() => {
              setAnalysisStarted(true);
              setInvestigationResult(null);
            }}
          >
            <Play size={14} />
            Run RCA analysis
          </Button>
        </div>
        <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {workspace.scenarios.map((scenario) => (
            <button
              key={scenario.key}
              type="button"
              onClick={() => {
                setSelectedKey(scenario.key);
                setAnalysisStarted(false);
                setInvestigationResult(null);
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
      </section>

      {!analysisStarted ? (
        <section className="rounded-lg border border-dashed bg-card p-8 text-center">
          <GitFork
            size={24}
            className="mx-auto text-primary"
            aria-hidden="true"
          />
          <h2 className="mt-3 text-sm font-semibold">
            Ready to analyze: {activeScenario.title}
          </h2>
          <p className="mx-auto mt-1 max-w-xl text-xs text-muted-foreground">
            Click <strong>Run RCA analysis</strong> above to render the
            interactive dependency blast-radius map, ranked cause hypotheses,
            confirmed evidence records, and DataOps AI Orchestrator Q&A.
          </p>
        </section>
      ) : (
        <>
          <section className="rounded-lg border bg-card p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="flex size-9 items-center justify-center rounded-lg bg-[#f0f5ff] text-[#335c9c]">
                  <GitFork size={18} aria-hidden="true" />
                </span>
                <div>
                  <h2 className="text-sm font-semibold">
                    Dependency graph & downstream impact
                  </h2>
                  <p className="font-mono text-[11px] text-muted-foreground">
                    Pipeline {workspace.graph.pipeline} v
                    {workspace.graph.version} · SHA-256{" "}
                    {workspace.graph_digest.slice(0, 16)}…
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <StatusPill status={analysis.assessment} />
                <span className="text-xs text-muted-foreground">
                  Primary failing component:{" "}
                  <strong>{analysis.primary_component}</strong>
                </span>
              </div>
            </div>

            <div className="mt-5">
              <TopologyMap
                graph={workspace.graph}
                graphDigest={workspace.graph_digest}
                analysis={analysis}
              />
            </div>
          </section>

          <section className="grid gap-4 xl:grid-cols-2">
            <div className="min-w-0 rounded-lg border bg-card p-5">
              <div className="flex items-center justify-between gap-3">
                <h2 className="text-sm font-semibold">
                  Ranked cause hypotheses (not causal proof)
                </h2>
                <StatusPill status={analysis.assessment} />
              </div>
              <div className="mt-4 space-y-3">
                {analysis.ranked_causes.map((cause, idx) => (
                  <div
                    key={`${cause.component}-${cause.mechanism}-${idx}`}
                    className="rounded-lg border p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold">
                        #{idx + 1} {titleCase(cause.mechanism)} (
                        {cause.component})
                      </p>
                      <StatusPill
                        status={cause.probable ? "guarded" : "simulated"}
                      />
                    </div>
                    <p className="mt-2 text-xs leading-5 text-muted-foreground">
                      {cause.explanation}
                    </p>
                    <div className="mt-3 flex flex-wrap gap-3 text-[11px] text-muted-foreground">
                      <span>Score: {cause.score}</span>
                      <span>Probable: {cause.probable ? "yes" : "no"}</span>
                      <span>
                        Supporting evidence: {cause.supporting_ids.length}
                      </span>
                      <span>
                        Contradicting evidence: {cause.contradicting_ids.length}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="min-w-0 space-y-4">
              <div className="min-w-0 rounded-lg border bg-card p-5">
                <h2 className="text-sm font-semibold">
                  Confirmed evidence records (
                  {analysis.confirmed_evidence.length})
                </h2>
                <div className="mt-3 space-y-2">
                  {analysis.confirmed_evidence.map((item) => (
                    <div
                      key={item.evidence_id}
                      className="rounded-md border bg-muted/30 p-3 text-xs"
                    >
                      <p className="break-all font-mono text-[11px] text-primary">
                        {item.evidence_id} · {titleCase(item.classification)}
                      </p>
                      <p className="mt-1 leading-5">{item.text}</p>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-lg border bg-card p-5">
                <h2 className="text-sm font-semibold">
                  Signal coverage & analysis limitations
                </h2>
                <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
                  {analysis.evidence.coverage.map((item) => (
                    <div
                      key={item.kind}
                      className="rounded-md border px-3 py-2 text-xs"
                    >
                      <p className="font-medium">{titleCase(item.kind)}</p>
                      <p className="text-[11px] text-muted-foreground">
                        {titleCase(item.status)}
                      </p>
                    </div>
                  ))}
                </div>
                {analysis.limitations.length > 0 && (
                  <ul className="mt-3 list-disc space-y-1 pl-4 text-xs text-muted-foreground">
                    {analysis.limitations.map((limitation) => (
                      <li key={limitation}>{limitation}</li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </section>

          <section className="rounded-lg border bg-card p-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="flex items-center gap-3">
                <span className="flex size-10 items-center justify-center rounded-lg bg-[#edf7f2] text-primary">
                  <Bot size={20} aria-hidden="true" />
                </span>
                <div>
                  <h2 className="text-sm font-semibold">
                    Ask the DataOps Orchestrator (bounded offline mode)
                  </h2>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Runs the real DataOpsOrchestrator over fixed read-only tools
                    ({workspace.tools.map((t) => t.name).join(", ")}) for{" "}
                    <strong>{activeScenario.title}</strong>.
                  </p>
                </div>
              </div>
              <StatusPill status="guarded" />
            </div>

            <div className="mt-4 grid gap-3 md:grid-cols-2">
              {workspace.tools.map((tool) => (
                <div
                  key={tool.name}
                  className="rounded-md border bg-muted/20 p-3 text-xs"
                >
                  <p className="font-semibold">Tool: {tool.name}</p>
                  <p className="mt-1 text-muted-foreground">{tool.scope}</p>
                  <p className="mt-1 text-[11px] text-primary">
                    {tool.restrictions}
                  </p>
                </div>
              ))}
            </div>

            <div className="mt-4 flex flex-wrap gap-2">
              {QUICK_QUESTIONS.map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => void handleAsk(sample)}
                  className="rounded-md border bg-muted/40 px-3 py-1.5 text-xs hover:border-primary/50"
                >
                  {sample}
                </button>
              ))}
            </div>

            <div className="mt-4 flex flex-col gap-3 sm:flex-row">
              <input
                aria-label="Investigation question"
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                maxLength={1000}
                className="min-w-0 flex-1 rounded-md border bg-background px-3 py-2 text-sm"
                placeholder="Ask about pipeline, Kafka lag, ETL failures, or Kubernetes workloads..."
              />
              <Button disabled={running} onClick={() => void handleAsk()}>
                <Sparkles size={15} />
                {running ? "Investigating…" : "Run grounded investigation"}
              </Button>
            </div>

            {askError && (
              <p className="mt-3 text-xs text-destructive">{askError}</p>
            )}

            {investigationResult && (
              <div className="mt-6 space-y-4 border-t pt-5">
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  <MetricTile
                    label="Orchestrator mode"
                    value={titleCase(investigationResult.report.mode)}
                    detail={`State: ${titleCase(investigationResult.report.state)}`}
                  />
                  <MetricTile
                    label="Tool call trace"
                    value={investigationResult.report.tool_trace.join(" → ")}
                    detail="Bounded fixed tools"
                  />
                  <MetricTile
                    label="Cited findings"
                    value={investigationResult.report.findings.length}
                    detail={`From ${investigationResult.report.evidence.length} SHA-256 evidence records`}
                  />
                  <MetricTile
                    label="Unverified hypotheses"
                    value={investigationResult.report.hypotheses.length}
                    detail="Never claimed as causal proof"
                  />
                </div>

                <div className="grid gap-4 lg:grid-cols-2">
                  <div className="min-w-0 rounded-lg border p-4">
                    <h3 className="flex items-center gap-2 text-xs font-semibold">
                      <SearchCheck size={15} className="text-primary" />
                      Backend-rendered findings
                    </h3>
                    <div className="mt-3 space-y-2">
                      {investigationResult.report.findings.map((finding) => (
                        <div
                          key={finding.id}
                          className="rounded border bg-muted/30 p-2.5 text-xs"
                        >
                          <p className="break-all font-mono text-[11px] text-primary">
                            [{finding.capability}] {finding.evidence_id}
                          </p>
                          <p className="mt-1">{finding.text}</p>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="min-w-0 space-y-4">
                    <div className="rounded-lg border p-4">
                      <h3 className="text-xs font-semibold">
                        Eligible unverified hypotheses
                      </h3>
                      <div className="mt-3 space-y-2">
                        {investigationResult.report.hypotheses.map((hyp) => (
                          <div
                            key={hyp.code}
                            className="rounded border bg-[#fff8ed] p-2.5 text-xs"
                          >
                            <p className="font-semibold">
                              {titleCase(hyp.code)} ({hyp.status})
                            </p>
                            <p className="mt-1 text-muted-foreground">
                              {hyp.text}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="rounded-lg border p-4">
                      <h3 className="flex items-center gap-2 text-xs font-semibold">
                        <ShieldCheck size={15} className="text-primary" />
                        SHA-256 hashed evidence digests
                      </h3>
                      <div className="mt-2 space-y-1.5 font-mono text-[11px] text-muted-foreground">
                        {investigationResult.report.evidence.map((ev) => (
                          <p key={ev.id} className="truncate">
                            {ev.source}: {ev.digest}
                          </p>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
