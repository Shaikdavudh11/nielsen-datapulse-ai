"use client";

import { useState } from "react";
import { Play, ShieldAlert, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  LoadingWorkspace,
  StatusPill,
  UnavailableWorkspace,
  WorkspaceHeader,
  titleCase,
} from "@/components/platform-ui";
import { usePlatformResource } from "@/hooks/use-platform-resource";
import {
  ApiError,
  fetchRemediationWorkspace,
  simulateRemediation,
  type RemediationSimulationRequest,
  type RemediationSimulationResponse,
} from "@/lib/api/client";

type ActionKind = NonNullable<RemediationSimulationRequest["action"]>;
type CheckName = NonNullable<
  RemediationSimulationRequest["unhealthy_checks"]
>[number];

const TARGETS_BY_ACTION: Record<ActionKind, string[]> = {
  restart_workload: ["consumer", "api", "frontend"],
  retry_processing_job: ["job"],
  scale_workload: ["consumer", "api", "frontend"],
  reprocess_records: ["dlq"],
  notify_operators: ["oncall", "dataops"],
};

export function RemediationWorkspace() {
  const { state, refresh } = usePlatformResource(
    fetchRemediationWorkspace,
    "The remediation workspace could not be loaded.",
  );

  const [action, setAction] = useState<ActionKind>("restart_workload");
  const [target, setTarget] = useState("consumer");
  const [desiredReplicas, setDesiredReplicas] = useState(2);
  const [recordCount, setRecordCount] = useState(250);
  const [operatorActor, setOperatorActor] = useState("operator-1");
  const [approverActor, setApproverActor] = useState("approver-2");
  const [approved, setApproved] = useState(true);
  const [apiResponseOk, setApiResponseOk] = useState(true);
  const [unhealthyChecks, setUnhealthyChecks] = useState<CheckName[]>([]);
  const [simulating, setSimulating] = useState(false);
  const [simResult, setSimResult] =
    useState<RemediationSimulationResponse | null>(null);
  const [simError, setSimError] = useState<string | null>(null);

  if (state.status === "loading") {
    return <LoadingWorkspace label="Loading remediation workspace" />;
  }
  if (state.status === "unavailable") {
    return (
      <UnavailableWorkspace
        title="Remediation workspace unavailable"
        error={state.error}
        onRetry={() => void refresh()}
      />
    );
  }

  const workspace = state.data;

  function handleActionChange(next: ActionKind) {
    setAction(next);
    setTarget(TARGETS_BY_ACTION[next][0]);
  }

  function toggleUnhealthyCheck(check: CheckName) {
    setUnhealthyChecks((prev) =>
      prev.includes(check)
        ? prev.filter((item) => item !== check)
        : [...prev, check],
    );
  }

  async function handleSimulate() {
    setSimulating(true);
    setSimError(null);
    try {
      const response = await simulateRemediation({
        action,
        target,
        current_replicas: action === "scale_workload" ? 1 : undefined,
        desired_replicas:
          action === "scale_workload" ? desiredReplicas : undefined,
        record_count: action === "reprocess_records" ? recordCount : undefined,
        operator_actor: operatorActor,
        approver_actor: approverActor,
        approved,
        api_response_ok: apiResponseOk,
        unhealthy_checks: unhealthyChecks,
      });
      setSimResult(response.data);
    } catch (error) {
      setSimError(
        error instanceof ApiError
          ? error.message
          : "Remediation simulation failed.",
      );
    } finally {
      setSimulating(false);
    }
  }

  return (
    <div className="space-y-7">
      <WorkspaceHeader
        eyebrow="Controlled Remediation & Recovery Verification"
        title="Recovery & action guardrails"
        description="Inspect all five action policies, test dual-actor approval and policy bounds interactively, and verify why API success alone never counts as successful recovery."
        onRefresh={() => {
          setSimResult(null);
          void refresh();
        }}
      />

      <section className="rounded-lg border bg-card p-5">
        <h2 className="text-sm font-semibold">
          Action policy matrix ({workspace.policies.length} actions)
        </h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b text-muted-foreground">
                <th className="py-2 pr-4 font-medium">Action</th>
                <th className="py-2 pr-4 font-medium">Allowed targets</th>
                <th className="py-2 pr-4 font-medium">Disruptive</th>
                <th className="py-2 pr-4 font-medium">Approval</th>
                <th className="py-2 pr-4 font-medium">Rollback</th>
                <th className="py-2 font-medium">Bounds</th>
              </tr>
            </thead>
            <tbody>
              {workspace.policies.map((policy) => (
                <tr key={policy.action} className="border-b last:border-0">
                  <td className="py-2.5 pr-4 font-semibold">
                    {titleCase(policy.action)}
                  </td>
                  <td className="py-2.5 pr-4 font-mono text-[11px]">
                    {policy.allowed_targets.join(", ")}
                  </td>
                  <td className="py-2.5 pr-4">
                    {policy.disruptive ? "Yes" : "No"}
                  </td>
                  <td className="py-2.5 pr-4">
                    {policy.requires_approval ? "Required" : "Optional"}
                  </td>
                  <td className="py-2.5 pr-4">{titleCase(policy.rollback)}</td>
                  <td className="py-2.5 text-muted-foreground">
                    {policy.max_scale_replicas != null
                      ? `Max replicas: ${policy.max_scale_replicas}`
                      : policy.max_reprocess_records != null
                        ? `Max records: ${policy.max_reprocess_records}`
                        : "Fixed target / no free-form payload"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="rounded-lg border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold">
              Interactive approval & recovery verification simulator
            </h2>
            <p className="mt-1 text-xs text-muted-foreground">
              Evaluates real policy bounds, self-approval protection, and all 6
              post-action recovery checks without mutating live infrastructure.
            </p>
          </div>
          <Button disabled={simulating} onClick={() => void handleSimulate()}>
            <Play size={14} />
            {simulating ? "Evaluating…" : "Evaluate guardrail"}
          </Button>
        </div>

        <div className="mt-4 grid gap-4 md:grid-cols-2 lg:grid-cols-4 text-xs">
          <label className="space-y-1">
            <span className="font-medium text-muted-foreground">Action</span>
            <select
              aria-label="Remediation action"
              value={action}
              onChange={(event) =>
                handleActionChange(event.target.value as ActionKind)
              }
              className="w-full rounded-md border bg-background px-2.5 py-2"
            >
              {workspace.policies.map((p) => (
                <option key={p.action} value={p.action}>
                  {titleCase(p.action)}
                </option>
              ))}
            </select>
          </label>

          <label className="space-y-1">
            <span className="font-medium text-muted-foreground">Target</span>
            <input
              aria-label="Target"
              value={target}
              onChange={(event) => setTarget(event.target.value)}
              className="w-full rounded-md border bg-background px-2.5 py-2"
            />
          </label>

          <label className="space-y-1">
            <span className="font-medium text-muted-foreground">
              Proposing operator
            </span>
            <input
              aria-label="Operator actor"
              value={operatorActor}
              onChange={(event) => setOperatorActor(event.target.value)}
              className="w-full rounded-md border bg-background px-2.5 py-2"
            />
          </label>

          <label className="space-y-1">
            <span className="font-medium text-muted-foreground">
              Approving actor
            </span>
            <input
              aria-label="Approver actor"
              value={approverActor}
              onChange={(event) => setApproverActor(event.target.value)}
              className="w-full rounded-md border bg-background px-2.5 py-2"
            />
          </label>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-5 text-xs">
          {action === "scale_workload" && (
            <label className="flex items-center gap-2">
              <span className="text-muted-foreground">Desired replicas:</span>
              <input
                type="number"
                min={1}
                max={20}
                value={desiredReplicas}
                onChange={(event) =>
                  setDesiredReplicas(Number(event.target.value))
                }
                className="w-20 rounded border bg-background px-2 py-1"
              />
            </label>
          )}
          {action === "reprocess_records" && (
            <label className="flex items-center gap-2">
              <span className="text-muted-foreground">Record count:</span>
              <input
                type="number"
                min={1}
                max={100000}
                value={recordCount}
                onChange={(event) => setRecordCount(Number(event.target.value))}
                className="w-28 rounded border bg-background px-2 py-1"
              />
            </label>
          )}
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={approved}
              onChange={(event) => setApproved(event.target.checked)}
            />
            Human approval granted
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={apiResponseOk}
              onChange={(event) => setApiResponseOk(event.target.checked)}
            />
            Provider API returned 200 OK
          </label>
        </div>

        <div className="mt-4 border-t pt-4">
          <p className="text-xs font-medium text-muted-foreground">
            Simulate unhealthy post-action recovery checks:
          </p>
          <div className="mt-2 flex flex-wrap gap-3 text-xs">
            {workspace.required_recovery_checks.map((check) => (
              <label key={check} className="flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={unhealthyChecks.includes(check)}
                  onChange={() => toggleUnhealthyCheck(check)}
                />
                {titleCase(check)}
              </label>
            ))}
          </div>
        </div>

        {simError && (
          <p className="mt-3 text-xs text-destructive">{simError}</p>
        )}

        {simResult && (
          <div className="mt-5 rounded-lg border bg-muted/20 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                {simResult.recovery_verified ? (
                  <ShieldCheck size={18} className="text-primary" />
                ) : (
                  <ShieldAlert size={18} className="text-destructive" />
                )}
                <p className="text-sm font-semibold">
                  Outcome: {titleCase(simResult.outcome)}
                </p>
              </div>
              <StatusPill status={simResult.outcome} />
            </div>
            <p className="mt-2 text-xs leading-5 text-muted-foreground">
              {simResult.reason}
            </p>
            <div className="mt-3 flex flex-wrap gap-3 text-[11px] text-muted-foreground">
              <span>Executed: {simResult.executed ? "yes" : "no"}</span>
              <span>API OK: {simResult.api_response_ok ? "yes" : "no"}</span>
              <span>
                Recovery verified: {simResult.recovery_verified ? "yes" : "no"}
              </span>
              <span>Rollback: {titleCase(simResult.rollback_procedure)}</span>
            </div>
            {simResult.checks.length > 0 && (
              <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {simResult.checks.map((check) => (
                  <div
                    key={check.name}
                    className="flex items-center justify-between rounded border bg-card px-3 py-2 text-xs"
                  >
                    <span>{titleCase(check.name)}</span>
                    <StatusPill status={check.status} />
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      <section className="space-y-4">
        <h2 className="text-sm font-semibold">
          Pre-verified remediation & recovery scenarios (
          {workspace.scenarios.length})
        </h2>
        <div className="grid gap-4 xl:grid-cols-2">
          {workspace.scenarios.map((scenario) => (
            <article
              key={scenario.name}
              className="rounded-lg border bg-card p-5"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="text-sm font-semibold">{scenario.name}</h3>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {titleCase(scenario.action)} on {scenario.target} ·
                    Rollback: {titleCase(scenario.rollback_procedure)}
                  </p>
                </div>
                <StatusPill status={scenario.state} />
              </div>
              <p className="mt-3 text-xs leading-5 text-muted-foreground">
                {scenario.guardrail}
              </p>
              <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
                <span className="rounded bg-muted p-2">
                  Approval{" "}
                  {scenario.requires_approval ? "required" : "optional"}
                </span>
                <span className="rounded bg-muted p-2">
                  API {scenario.api_response_ok ? "accepted" : "blocked"}
                </span>
                <span className="rounded bg-muted p-2">
                  Recovery {scenario.recovery_verified ? "verified" : "failed"}
                </span>
              </div>
              {scenario.checks.length > 0 && (
                <div className="mt-4 grid gap-2 sm:grid-cols-2">
                  {scenario.checks.map((check) => (
                    <div
                      key={check.name}
                      className="flex items-center justify-between rounded border px-3 py-2 text-xs"
                    >
                      <span>{titleCase(check.name)}</span>
                      <StatusPill status={check.status} />
                    </div>
                  ))}
                </div>
              )}
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}
