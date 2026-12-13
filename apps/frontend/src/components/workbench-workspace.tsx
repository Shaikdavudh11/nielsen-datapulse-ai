"use client";

import { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  ClipboardList,
  Lock,
  Play,
  RotateCcw,
  SearchCheck,
  ShieldAlert,
  ShieldCheck,
  UserCheck,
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
import {
  ApiError,
  fetchWorkbenchState,
  workbenchDecideAction,
  workbenchInvestigateIncident,
  workbenchOpenIncident,
  workbenchProposeAction,
  workbenchResetDemo,
  type OpenIncidentRequest,
  type ProposeActionRequest,
  type WorkbenchStateResponse,
  type WorkspaceRole,
} from "@/lib/api/client";
import { cn } from "@/lib/utils";

const DEFAULT_ACTORS: Record<WorkspaceRole, string> = {
  viewer: "viewer-guest",
  operator: "operator-alice",
  approver: "approver-bob",
};

const INCIDENT_PRESETS: {
  id: OpenIncidentRequest["preset"];
  label: string;
}[] = [
  { id: "consumer_lag", label: "Consumer lag breach" },
  { id: "etl_failure", label: "ETL job failure" },
  { id: "schema_drift", label: "Schema drift" },
  { id: "incomplete_dataset", label: "Incomplete dataset" },
];

export function WorkbenchWorkspace() {
  const [role, setRole] = useState<WorkspaceRole>("operator");
  const [actor, setActor] = useState<string>(DEFAULT_ACTORS.operator);
  const [state, setState] = useState<
    | { status: "loading" }
    | { status: "ready"; data: WorkbenchStateResponse }
    | { status: "unavailable"; error: ApiError }
  >({ status: "loading" });

  const [preset, setPreset] =
    useState<OpenIncidentRequest["preset"]>("consumer_lag");
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(
    null,
  );
  const [question, setQuestion] = useState(
    "Why did this pipeline fail and what is the consumer pod status?",
  );
  const [actionKind, setActionKind] =
    useState<NonNullable<ProposeActionRequest["action"]>>("restart_workload");
  const [actionTarget, setActionTarget] = useState("consumer");
  const [simulateApiOk, setSimulateApiOk] = useState(true);
  const [simulateUnhealthy, setSimulateUnhealthy] = useState(false);

  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{
    kind: "ok" | "error";
    text: string;
  } | null>(null);

  const load = useCallback(async (r: WorkspaceRole, a: string) => {
    setState({ status: "loading" });
    try {
      const response = await fetchWorkbenchState(r, a);
      setState({ status: "ready", data: response.data });
    } catch (error) {
      setState({
        status: "unavailable",
        error:
          error instanceof ApiError
            ? error
            : new ApiError(
                "network_error",
                "Workbench could not be loaded.",
                crypto.randomUUID(),
              ),
      });
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetchWorkbenchState("operator", DEFAULT_ACTORS.operator, {
      signal: controller.signal,
    })
      .then((response) => {
        setState({ status: "ready", data: response.data });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setState({
          status: "unavailable",
          error:
            error instanceof ApiError
              ? error
              : new ApiError(
                  "network_error",
                  "Workbench could not be loaded.",
                  crypto.randomUUID(),
                ),
        });
      });
    return () => controller.abort();
  }, []);

  function switchRole(nextRole: WorkspaceRole) {
    const nextActor = DEFAULT_ACTORS[nextRole];
    setRole(nextRole);
    setActor(nextActor);
    setFeedback(null);
    void load(nextRole, nextActor);
  }

  async function runAction(
    fn: () => Promise<{ data: WorkbenchStateResponse }>,
    successMessage: string,
  ) {
    setBusy(true);
    setFeedback(null);
    try {
      const result = await fn();
      setState({ status: "ready", data: result.data });
      if (result.data.incidents.length > 0 && !selectedIncidentId) {
        setSelectedIncidentId(result.data.incidents[0].id);
      }
      setFeedback({ kind: "ok", text: successMessage });
    } catch (error) {
      setFeedback({
        kind: "error",
        text:
          error instanceof ApiError
            ? error.message
            : "Workbench action failed.",
      });
    } finally {
      setBusy(false);
    }
  }

  if (state.status === "loading") {
    return <LoadingWorkspace label="Loading incident workbench" />;
  }
  if (state.status === "unavailable") {
    return (
      <UnavailableWorkspace
        title="Incident workbench unavailable"
        error={state.error}
        onRetry={() => void load(role, actor)}
      />
    );
  }

  const wb = state.data;
  const activeIncident =
    wb.incidents.find((i) => i.id === selectedIncidentId) ??
    wb.incidents[0] ??
    null;

  return (
    <div className="space-y-7">
      <WorkspaceHeader
        eyebrow="Closed-Loop Stateful DataOps & RBAC"
        title="Incident workbench"
        description={wb.disclosure}
        onRefresh={() => void load(role, actor)}
        actions={
          wb.persistence_mode === "memory_demo" ? (
            <Button
              variant="outline"
              disabled={busy}
              onClick={() =>
                void runAction(
                  () => workbenchResetDemo(role, actor),
                  "Demo workbench reset.",
                )
              }
            >
              <RotateCcw size={14} />
              Reset demo
            </Button>
          ) : undefined
        }
      />

      <section className="grid gap-3 md:grid-cols-4">
        <MetricTile
          label="Persistence mode"
          value={
            wb.persistence_mode === "postgresql" ? "PostgreSQL" : "Memory demo"
          }
          detail="Uses real Incident/Audit models"
        />
        <MetricTile
          label="Active role"
          value={titleCase(role)}
          detail={`Actor: ${actor}`}
        />
        <MetricTile
          label="Open / total incidents"
          value={`${wb.incidents.filter((i) => i.status === "open").length} / ${wb.incidents.length}`}
          detail="Resolves only after 6 checks pass"
        />
        <MetricTile
          label="Immutable audit events"
          value={wb.audit_logs.length}
          detail="Append-only event history"
        />
      </section>

      <section className="rounded-lg border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="flex size-9 items-center justify-center rounded-lg bg-[#edf7f2] text-primary">
              <UserCheck size={18} aria-hidden="true" />
            </span>
            <div>
              <h2 className="text-sm font-semibold">
                Workspace RBAC role & actor selector
              </h2>
              <p className="text-xs text-muted-foreground">
                Switch roles or keep the same actor ID across roles to test
                self-approval and permission guardrails.
              </p>
            </div>
          </div>
          <label className="flex items-center gap-2 text-xs">
            <span className="text-muted-foreground">Actor ID:</span>
            <input
              aria-label="Workspace actor"
              value={actor}
              onChange={(event) => setActor(event.target.value)}
              className="rounded border bg-background px-2.5 py-1 font-mono text-xs"
            />
          </label>
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-3">
          {wb.roles.map((spec) => (
            <button
              key={spec.role}
              type="button"
              aria-pressed={role === spec.role}
              onClick={() => switchRole(spec.role)}
              className={cn(
                "rounded-lg border p-3.5 text-left transition-colors",
                role === spec.role
                  ? "border-primary bg-[#edf7f2]"
                  : "hover:bg-muted/60",
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold">
                  {titleCase(spec.role)}
                </span>
                <StatusPill
                  status={
                    spec.role === "viewer"
                      ? "simulated"
                      : spec.role === "operator"
                        ? "guarded"
                        : "implemented"
                  }
                />
              </div>
              <p className="mt-1.5 text-[11px] leading-4 text-muted-foreground">
                {spec.summary}
              </p>
            </button>
          ))}
        </div>

        {feedback && (
          <div
            role="status"
            className={cn(
              "mt-4 flex items-center gap-2 rounded-md px-3 py-2 text-xs font-medium",
              feedback.kind === "ok"
                ? "bg-[#edf7f2] text-primary"
                : "bg-[#fff1ed] text-destructive",
            )}
          >
            {feedback.kind === "ok" ? (
              <CheckCircle2 size={15} />
            ) : (
              <Lock size={15} />
            )}
            {feedback.text}
          </div>
        )}
      </section>

      <section className="grid gap-4 xl:grid-cols-2">
        <div className="min-w-0 space-y-4">
          <div className="rounded-lg border bg-card p-5">
            <h2 className="text-sm font-semibold">
              1. Trigger & open incident
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Requires Operator or Approver role.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {INCIDENT_PRESETS.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setPreset(item.id)}
                  className={cn(
                    "rounded-md border px-3 py-1.5 text-xs",
                    preset === item.id
                      ? "border-primary bg-[#edf7f2] font-medium"
                      : "hover:bg-muted/60",
                  )}
                >
                  {item.label}
                </button>
              ))}
            </div>
            <Button
              className="mt-4"
              disabled={busy}
              onClick={() =>
                void runAction(
                  () => workbenchOpenIncident({ preset }, role, actor),
                  `Triggered ${titleCase(preset)} incident.`,
                )
              }
            >
              <Play size={14} />
              Open incident
            </Button>
          </div>

          <div className="rounded-lg border bg-card p-5">
            <h2 className="text-sm font-semibold">
              Tracked incidents ({wb.incidents.length})
            </h2>
            {wb.incidents.length === 0 ? (
              <p className="mt-3 text-xs text-muted-foreground">
                No incidents yet. Open one above to start the closed-loop flow.
              </p>
            ) : (
              <div className="mt-3 space-y-2">
                {wb.incidents.map((inc) => (
                  <button
                    key={inc.id}
                    type="button"
                    onClick={() => setSelectedIncidentId(inc.id)}
                    className={cn(
                      "flex w-full items-center justify-between gap-3 rounded-lg border p-3 text-left text-xs",
                      activeIncident?.id === inc.id
                        ? "border-primary bg-[#edf7f2]"
                        : "hover:bg-muted/50",
                    )}
                  >
                    <div className="min-w-0">
                      <p className="font-semibold">{titleCase(inc.rule)}</p>
                      <p className="truncate font-mono text-[11px] text-muted-foreground">
                        {inc.id}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusPill status={inc.severity} />
                      <StatusPill
                        status={
                          inc.status === "resolved" ? "verified" : "breached"
                        }
                      />
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>

          {activeIncident && (
            <div className="rounded-lg border bg-card p-5">
              <div className="flex items-center gap-2">
                <SearchCheck size={16} className="text-primary" />
                <h2 className="text-sm font-semibold">
                  2. Investigate selected incident
                </h2>
              </div>
              <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                <input
                  aria-label="Workbench question"
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  className="min-w-0 flex-1 rounded-md border bg-background px-3 py-2 text-xs"
                />
                <Button
                  size="sm"
                  disabled={busy}
                  onClick={() =>
                    void runAction(
                      () =>
                        workbenchInvestigateIncident(
                          activeIncident.id,
                          { question },
                          role,
                          actor,
                        ),
                      "Bounded investigation completed.",
                    )
                  }
                >
                  Investigate
                </Button>
              </div>
              {wb.investigations
                .filter((inv) => inv.incident_id === activeIncident.id)
                .slice(0, 2)
                .map((inv) => (
                  <div
                    key={inv.id}
                    className="mt-3 rounded border bg-muted/30 p-3 text-xs"
                  >
                    <p className="font-medium">
                      Tools: {inv.intent.join(" → ")} · Findings:{" "}
                      {inv.report?.findings.length ?? 0}
                    </p>
                    {inv.report?.findings.slice(0, 2).map((f) => (
                      <p key={f.id} className="mt-1 text-muted-foreground">
                        • {f.text}
                      </p>
                    ))}
                  </div>
                ))}
            </div>
          )}
        </div>

        <div className="min-w-0 space-y-4">
          <div className="rounded-lg border bg-card p-5">
            <div className="flex items-center gap-2">
              <ShieldAlert size={16} className="text-primary" />
              <h2 className="text-sm font-semibold">
                3. Propose remediation action
              </h2>
            </div>
            {!activeIncident ? (
              <p className="mt-3 text-xs text-muted-foreground">
                Select or open an incident first.
              </p>
            ) : (
              <div className="mt-3 space-y-3 text-xs">
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="space-y-1">
                    <span className="text-muted-foreground">Action</span>
                    <select
                      aria-label="Workbench action"
                      value={actionKind}
                      onChange={(event) => {
                        const next = event.target.value as NonNullable<
                          ProposeActionRequest["action"]
                        >;
                        setActionKind(next);
                        setActionTarget(
                          next === "retry_processing_job"
                            ? "job"
                            : next === "reprocess_records"
                              ? "dlq"
                              : next === "notify_operators"
                                ? "oncall"
                                : "consumer",
                        );
                      }}
                      className="w-full rounded border bg-background px-2.5 py-2"
                    >
                      <option value="restart_workload">Restart workload</option>
                      <option value="scale_workload">Scale workload</option>
                      <option value="retry_processing_job">
                        Retry processing job
                      </option>
                      <option value="reprocess_records">
                        Reprocess DLQ records
                      </option>
                      <option value="notify_operators">Notify operators</option>
                    </select>
                  </label>
                  <label className="space-y-1">
                    <span className="text-muted-foreground">Target</span>
                    <input
                      aria-label="Workbench target"
                      value={actionTarget}
                      onChange={(event) => setActionTarget(event.target.value)}
                      className="w-full rounded border bg-background px-2.5 py-2"
                    />
                  </label>
                </div>
                <Button
                  disabled={busy}
                  onClick={() =>
                    void runAction(
                      () =>
                        workbenchProposeAction(
                          {
                            incident_id: activeIncident.id,
                            action: actionKind,
                            target: actionTarget,
                            current_replicas:
                              actionKind === "scale_workload" ? 1 : undefined,
                            desired_replicas:
                              actionKind === "scale_workload" ? 2 : undefined,
                            record_count:
                              actionKind === "reprocess_records"
                                ? 100
                                : undefined,
                          },
                          role,
                          actor,
                        ),
                      "Remediation proposal recorded.",
                    )
                  }
                >
                  Propose remediation
                </Button>
              </div>
            )}
          </div>

          <div className="rounded-lg border bg-card p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <ShieldCheck size={16} className="text-primary" />
                <h2 className="text-sm font-semibold">
                  4. Dual-actor approval & 6-check verification
                </h2>
              </div>
              <div className="flex flex-wrap gap-3 text-[11px]">
                <label className="flex items-center gap-1">
                  <input
                    type="checkbox"
                    checked={simulateApiOk}
                    onChange={(event) => setSimulateApiOk(event.target.checked)}
                  />
                  API 200 OK
                </label>
                <label className="flex items-center gap-1">
                  <input
                    type="checkbox"
                    checked={simulateUnhealthy}
                    onChange={(event) =>
                      setSimulateUnhealthy(event.target.checked)
                    }
                  />
                  Keep lag unhealthy
                </label>
              </div>
            </div>

            {wb.actions.length === 0 ? (
              <p className="mt-3 text-xs text-muted-foreground">
                No remediation proposals yet.
              </p>
            ) : (
              <div className="mt-3 space-y-3">
                {wb.actions.map((act) => (
                  <div key={act.id} className="rounded-lg border p-3.5 text-xs">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold">
                          {titleCase(act.action)} on {act.target}
                        </p>
                        <p className="mt-0.5 break-all font-mono text-[11px] text-muted-foreground">
                          Proposed by {act.created_by}
                        </p>
                      </div>
                      <StatusPill
                        status={
                          act.state === "succeeded" ? "verified" : act.state
                        }
                      />
                    </div>
                    {act.state === "proposed" && (
                      <div className="mt-3 flex flex-wrap gap-2">
                        <Button
                          size="sm"
                          disabled={busy}
                          onClick={() =>
                            void runAction(
                              () =>
                                workbenchDecideAction(
                                  act.id,
                                  {
                                    decision: "approve",
                                    reason:
                                      "Approved after evidence inspection",
                                    simulate_api_ok: simulateApiOk,
                                    unhealthy_checks: simulateUnhealthy
                                      ? ["consumer_lag", "downstream_health"]
                                      : [],
                                  },
                                  role,
                                  actor,
                                ),
                              "Approval decision processed.",
                            )
                          }
                        >
                          Approve & verify
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy}
                          onClick={() =>
                            void runAction(
                              () =>
                                workbenchDecideAction(
                                  act.id,
                                  {
                                    decision: "reject",
                                    reason: "Rejected by approver",
                                    simulate_api_ok: true,
                                    unhealthy_checks: [],
                                  },
                                  role,
                                  actor,
                                ),
                              "Remediation proposal rejected.",
                            )
                          }
                        >
                          Reject
                        </Button>
                      </div>
                    )}
                    {act.verification && (
                      <div className="mt-3 grid gap-1.5 sm:grid-cols-2">
                        {act.verification.checks.map((check) => (
                          <div
                            key={check.name}
                            className="flex items-center justify-between rounded border bg-muted/30 px-2.5 py-1.5 text-[11px]"
                          >
                            <span>{titleCase(check.name)}</span>
                            <StatusPill status={check.status} />
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </section>

      <section className="rounded-lg border bg-card p-5">
        <div className="flex items-center gap-2">
          <ClipboardList size={17} className="text-primary" />
          <h2 className="text-sm font-semibold">
            5. Append-only audit log ({wb.audit_logs.length})
          </h2>
        </div>
        {wb.audit_logs.length === 0 ? (
          <p className="mt-3 text-xs text-muted-foreground">
            Audit events will appear here as incidents, investigations, and
            approvals occur.
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b text-muted-foreground">
                  <th className="py-2 pr-3 font-medium">Action</th>
                  <th className="py-2 pr-3 font-medium">Resource</th>
                  <th className="py-2 pr-3 font-medium">Actor UUID</th>
                  <th className="py-2 font-medium">Occurred at</th>
                </tr>
              </thead>
              <tbody>
                {wb.audit_logs.slice(0, 12).map((entry) => (
                  <tr key={entry.id} className="border-b last:border-0">
                    <td className="py-2 pr-3 font-mono text-[11px] font-semibold">
                      {entry.action}
                    </td>
                    <td className="py-2 pr-3">
                      {titleCase(entry.resource_type)}
                    </td>
                    <td className="py-2 pr-3 font-mono text-[11px] text-muted-foreground">
                      {entry.actor_id}
                    </td>
                    <td className="py-2 font-mono text-[11px]">
                      {new Date(entry.occurred_at).toISOString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
