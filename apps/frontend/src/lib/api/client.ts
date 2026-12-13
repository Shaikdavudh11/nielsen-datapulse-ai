import { getApiBaseUrl } from "./config";
import type { components } from "./schema";

export type HealthResponse = components["schemas"]["HealthResponse"];
export type PlatformOverviewResponse =
  components["schemas"]["PlatformOverviewResponse"];
export type PipelinesWorkspaceResponse =
  components["schemas"]["PipelinesWorkspaceResponse"];
export type PipelineSimulationRequest =
  components["schemas"]["PipelineSimulationRequest"];
export type PipelineSimulationResponse =
  components["schemas"]["PipelineSimulationResponse"];
export type InvestigationsWorkspaceResponse =
  components["schemas"]["InvestigationsWorkspaceResponse"];
export type InvestigateRequest = components["schemas"]["InvestigateRequest"];
export type InvestigateResponse = components["schemas"]["InvestigateResponse"];
export type TriageRunRequest = components["schemas"]["TriageRunRequest"];
export type TriageRunResponse = components["schemas"]["TriageRunResponse"];
export type RemediationWorkspaceResponse =
  components["schemas"]["RemediationWorkspaceResponse"];
export type RemediationSimulationRequest =
  components["schemas"]["RemediationSimulationRequest"];
export type RemediationSimulationResponse =
  components["schemas"]["RemediationSimulationResponse"];
export type PlatformReportsDetailResponse =
  components["schemas"]["PlatformReportsDetailResponse"];
export type EvaluationReport = components["schemas"]["EvaluationReport"];
export type MarkdownExportResponse =
  components["schemas"]["MarkdownExportResponse"];
export type SystemPostureResponse =
  components["schemas"]["SystemPostureResponse"];
export type ArchitectureInventoryResponse =
  components["schemas"]["ArchitectureInventoryResponse"];
export type WorkbenchStateResponse =
  components["schemas"]["WorkbenchStateResponse"];
export type OpenIncidentRequest = components["schemas"]["OpenIncidentRequest"];
export type InvestigateIncidentRequest =
  components["schemas"]["InvestigateIncidentRequest"];
export type ProposeActionRequest =
  components["schemas"]["ProposeActionRequest"];
export type ApproveActionRequest =
  components["schemas"]["ApproveActionRequest"];
export type TelemetrySeriesResponse =
  components["schemas"]["TelemetrySeriesResponse"];
export type McpToolsResponse = components["schemas"]["McpToolsResponse"];
export type RedTeamRequest = components["schemas"]["RedTeamRequest"];
export type RedTeamResponse = components["schemas"]["RedTeamResponse"];
export type WorkspaceRole = WorkbenchStateResponse["active_role"];

export type HealthResult = { health: HealthResponse; requestId: string };
export type PlatformOverviewResult = {
  overview: PlatformOverviewResponse;
  requestId: string;
};
export type ApiResult<T> = { data: T; requestId: string };

export type ApiErrorCode =
  | "network_error"
  | "timeout"
  | "cancelled"
  | "invalid_response"
  | "stale_response"
  | "not_ready"
  | "http_error";

export class ApiError extends Error {
  constructor(
    public readonly code: ApiErrorCode,
    message: string,
    public readonly requestId: string,
    public readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isHealthResponse(value: unknown): value is HealthResponse {
  if (!isRecord(value)) return false;
  return (
    value.status === "ok" &&
    value.scope === "application" &&
    typeof value.service === "string" &&
    value.service.length > 0 &&
    value.service.length <= 100 &&
    typeof value.version === "string" &&
    value.version.length > 0 &&
    value.version.length <= 50 &&
    typeof value.environment === "string" &&
    ["development", "test", "production"].includes(value.environment) &&
    typeof value.checked_at === "string" &&
    /(Z|[+-]\d{2}:\d{2})$/.test(value.checked_at) &&
    Number.isFinite(Date.parse(value.checked_at)) &&
    Array.isArray(value.checks) &&
    value.checks.length === 1 &&
    value.checks.every(
      (check) =>
        isRecord(check) &&
        check.name === "application" &&
        check.status === "ok",
    )
  );
}

function isPlatformOverviewResponse(
  value: unknown,
): value is PlatformOverviewResponse {
  if (!isRecord(value)) return false;
  const pipeline = value.pipeline;
  const incidents = value.incidents;
  const reports = value.reports;
  const failureEvaluation = value.failure_evaluation;
  return (
    value.source === "demo" &&
    typeof value.generated_at === "string" &&
    typeof value.disclosure === "string" &&
    Array.isArray(value.capabilities) &&
    value.capabilities.length >= 1 &&
    isRecord(pipeline) &&
    typeof pipeline.group === "string" &&
    ["healthy", "degraded", "unknown"].includes(String(pipeline.status)) &&
    Array.isArray(pipeline.rule_results) &&
    isRecord(incidents) &&
    typeof incidents.open_count === "number" &&
    Array.isArray(incidents.rules) &&
    Array.isArray(value.remediation) &&
    isRecord(reports) &&
    typeof reports.report_count === "number" &&
    typeof reports.cost_summary === "string" &&
    isRecord(failureEvaluation) &&
    typeof failureEvaluation.scenario_count === "number" &&
    Array.isArray(failureEvaluation.scenarios)
  );
}

const uuidPattern =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

type RequestOptions<T> = {
  path: string;
  label: string;
  method?: "GET" | "POST";
  body?: unknown;
  extraHeaders?: Record<string, string>;
  signal?: AbortSignal;
  timeoutMs?: number;
  validate?: (value: unknown) => value is T;
  invalidMessage?: string;
  extraCheck?: (data: T, correlation: string) => void;
};

async function requestJson<T>({
  path,
  label,
  method = "GET",
  body,
  extraHeaders,
  signal,
  timeoutMs = 5000,
  validate,
  invalidMessage,
  extraCheck,
}: RequestOptions<T>): Promise<ApiResult<T>> {
  const requestId = crypto.randomUUID();
  const controller = new AbortController();
  let timedOut = false;
  const cancel = () => controller.abort();
  if (signal?.aborted) {
    throw new ApiError("cancelled", "The check was cancelled.", requestId);
  }
  signal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  try {
    const headers: Record<string, string> = {
      Accept: "application/json",
      "X-Request-ID": requestId,
      ...extraHeaders,
    };
    if (body !== undefined) {
      headers["Content-Type"] = "application/json";
    }
    const response = await fetch(`${getApiBaseUrl()}${path}`, {
      method,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
      cache: "no-store",
      mode: "cors",
      credentials: "omit",
      headers,
    });
    const returnedId = response.headers.get("X-Request-ID");
    const correlation =
      returnedId && uuidPattern.test(returnedId) ? returnedId : requestId;
    const contentType = response.headers.get("content-type") ?? "";
    if (!contentType.toLowerCase().includes("application/json")) {
      throw new ApiError(
        "invalid_response",
        `The ${label} returned an unreadable response.`,
        correlation,
        response.status,
      );
    }
    let data: unknown;
    try {
      data = await response.json();
    } catch {
      throw new ApiError(
        "invalid_response",
        `The ${label} returned an unreadable response.`,
        correlation,
        response.status,
      );
    }
    if (!response.ok) {
      const errorCode =
        isRecord(data) && isRecord(data.error) ? data.error.code : undefined;
      const errorMessage =
        isRecord(data) && isRecord(data.error) ? data.error.message : undefined;
      const notReady = errorCode === "not_ready";
      const safeUserMessage =
        typeof errorMessage === "string" &&
        typeof errorCode === "string" &&
        ["permission_denied", "policy_violation", "conflict"].includes(
          errorCode,
        )
          ? errorMessage
          : undefined;
      throw new ApiError(
        notReady ? "not_ready" : "http_error",
        notReady
          ? "The application is starting or stopping. Try again shortly."
          : (safeUserMessage ?? `The ${label} could not be completed.`),
        correlation,
        response.status,
      );
    }
    if (validate ? !validate(data) : !isRecord(data)) {
      throw new ApiError(
        "invalid_response",
        invalidMessage ?? `The ${label} did not match the expected format.`,
        correlation,
        response.status,
      );
    }
    const typed = data as T;
    if (extraCheck) {
      extraCheck(typed, correlation);
    }
    return { data: typed, requestId: correlation };
  } catch (error) {
    if (timedOut) {
      throw new ApiError(
        "timeout",
        `The ${label} took too long to respond.`,
        requestId,
      );
    }
    if (signal?.aborted) {
      throw new ApiError("cancelled", "The check was cancelled.", requestId);
    }
    if (error instanceof ApiError) throw error;
    throw new ApiError(
      "network_error",
      `We couldn’t reach the ${label}. Check that the API is running, then try again.`,
      requestId,
    );
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", cancel);
  }
}

export async function fetchHealth({
  signal,
  timeoutMs = 5000,
}: { signal?: AbortSignal; timeoutMs?: number } = {}): Promise<HealthResult> {
  const { data, requestId } = await requestJson<HealthResponse>({
    path: "/api/v1/health",
    label: "application",
    signal,
    timeoutMs,
    validate: isHealthResponse,
    invalidMessage: "The health response did not match the expected format.",
    extraCheck: (health, correlation) => {
      if (Math.abs(Date.now() - Date.parse(health.checked_at)) > 60_000) {
        throw new ApiError(
          "stale_response",
          "The check timestamp is out of date. Confirm the application clock and try again.",
          correlation,
        );
      }
    },
  });
  return { health: data, requestId };
}

export async function fetchPlatformOverview({
  signal,
  timeoutMs = 5000,
}: {
  signal?: AbortSignal;
  timeoutMs?: number;
} = {}): Promise<PlatformOverviewResult> {
  const { data, requestId } = await requestJson<PlatformOverviewResponse>({
    path: "/api/v1/platform/overview",
    label: "platform overview",
    signal,
    timeoutMs,
    validate: isPlatformOverviewResponse,
  });
  return { overview: data, requestId };
}

export function fetchPipelinesWorkspace(options?: {
  signal?: AbortSignal;
  timeoutMs?: number;
}): Promise<ApiResult<PipelinesWorkspaceResponse>> {
  return requestJson<PipelinesWorkspaceResponse>({
    path: "/api/v1/platform/pipelines",
    label: "pipelines workspace",
    ...options,
  });
}

export function simulatePipeline(
  payload: Partial<PipelineSimulationRequest>,
  options?: { signal?: AbortSignal; timeoutMs?: number },
): Promise<ApiResult<PipelineSimulationResponse>> {
  return requestJson<PipelineSimulationResponse>({
    path: "/api/v1/platform/pipelines/simulate",
    label: "pipeline simulation",
    method: "POST",
    body: payload,
    ...options,
  });
}

export function fetchInvestigationsWorkspace(options?: {
  signal?: AbortSignal;
  timeoutMs?: number;
}): Promise<ApiResult<InvestigationsWorkspaceResponse>> {
  return requestJson<InvestigationsWorkspaceResponse>({
    path: "/api/v1/platform/investigations",
    label: "investigations workspace",
    ...options,
  });
}

export function runInvestigation(
  payload: InvestigateRequest,
  options?: { signal?: AbortSignal; timeoutMs?: number },
): Promise<ApiResult<InvestigateResponse>> {
  return requestJson<InvestigateResponse>({
    path: "/api/v1/platform/investigate",
    label: "DataOps investigation",
    method: "POST",
    body: payload,
    ...options,
  });
}

export function runPlatformTriage(
  payload: TriageRunRequest,
  options?: { signal?: AbortSignal; timeoutMs?: number },
): Promise<ApiResult<TriageRunResponse>> {
  return requestJson<TriageRunResponse>({
    path: "/api/v1/platform/triage/run",
    label: "end-to-end triage",
    method: "POST",
    body: payload,
    ...options,
  });
}

export function fetchRemediationWorkspace(options?: {
  signal?: AbortSignal;
  timeoutMs?: number;
}): Promise<ApiResult<RemediationWorkspaceResponse>> {
  return requestJson<RemediationWorkspaceResponse>({
    path: "/api/v1/platform/remediation",
    label: "remediation workspace",
    ...options,
  });
}

export function simulateRemediation(
  payload: Partial<RemediationSimulationRequest>,
  options?: { signal?: AbortSignal; timeoutMs?: number },
): Promise<ApiResult<RemediationSimulationResponse>> {
  return requestJson<RemediationSimulationResponse>({
    path: "/api/v1/platform/remediation/simulate",
    label: "remediation simulator",
    method: "POST",
    body: payload,
    ...options,
  });
}

export function fetchReportsDetail(options?: {
  signal?: AbortSignal;
  timeoutMs?: number;
}): Promise<ApiResult<PlatformReportsDetailResponse>> {
  return requestJson<PlatformReportsDetailResponse>({
    path: "/api/v1/platform/reports/detail",
    label: "operational reports",
    ...options,
  });
}

export function fetchFailureEvaluation(options?: {
  signal?: AbortSignal;
  timeoutMs?: number;
}): Promise<ApiResult<EvaluationReport>> {
  return requestJson<EvaluationReport>({
    path: "/api/v1/platform/failure-evaluation",
    label: "failure evaluation",
    ...options,
  });
}

export function fetchFailureEvaluationMarkdown(options?: {
  signal?: AbortSignal;
  timeoutMs?: number;
}): Promise<ApiResult<MarkdownExportResponse>> {
  return requestJson<MarkdownExportResponse>({
    path: "/api/v1/platform/failure-evaluation/export",
    label: "failure evaluation export",
    ...options,
  });
}

export function fetchSystemPosture(options?: {
  signal?: AbortSignal;
  timeoutMs?: number;
}): Promise<ApiResult<SystemPostureResponse>> {
  return requestJson<SystemPostureResponse>({
    path: "/api/v1/platform/system",
    label: "system posture",
    ...options,
  });
}

export function fetchArchitectureInventory(options?: {
  signal?: AbortSignal;
  timeoutMs?: number;
}): Promise<ApiResult<ArchitectureInventoryResponse>> {
  return requestJson<ArchitectureInventoryResponse>({
    path: "/api/v1/platform/architecture",
    label: "architecture inventory",
    ...options,
  });
}

function workbenchHeaders(role: WorkspaceRole, actor: string) {
  return {
    "X-Datapulse-Role": role,
    "X-Datapulse-Actor": actor,
  };
}

export function fetchWorkbenchState(
  role: WorkspaceRole = "viewer",
  actor = "viewer-guest",
  options?: { signal?: AbortSignal; timeoutMs?: number },
): Promise<ApiResult<WorkbenchStateResponse>> {
  return requestJson<WorkbenchStateResponse>({
    path: "/api/v1/platform/workbench",
    label: "incident workbench",
    extraHeaders: workbenchHeaders(role, actor),
    ...options,
  });
}

export function workbenchOpenIncident(
  payload: OpenIncidentRequest,
  role: WorkspaceRole,
  actor: string,
): Promise<ApiResult<WorkbenchStateResponse>> {
  return requestJson<WorkbenchStateResponse>({
    path: "/api/v1/platform/workbench/incidents",
    label: "incident creation",
    method: "POST",
    body: payload,
    extraHeaders: workbenchHeaders(role, actor),
  });
}

export function workbenchInvestigateIncident(
  incidentId: string,
  payload: InvestigateIncidentRequest,
  role: WorkspaceRole,
  actor: string,
): Promise<ApiResult<WorkbenchStateResponse>> {
  return requestJson<WorkbenchStateResponse>({
    path: `/api/v1/platform/workbench/incidents/${incidentId}/investigate`,
    label: "incident investigation",
    method: "POST",
    body: payload,
    extraHeaders: workbenchHeaders(role, actor),
  });
}

export function workbenchProposeAction(
  payload: ProposeActionRequest,
  role: WorkspaceRole,
  actor: string,
): Promise<ApiResult<WorkbenchStateResponse>> {
  return requestJson<WorkbenchStateResponse>({
    path: "/api/v1/platform/workbench/actions",
    label: "remediation proposal",
    method: "POST",
    body: payload,
    extraHeaders: workbenchHeaders(role, actor),
  });
}

export function workbenchDecideAction(
  actionId: string,
  payload: ApproveActionRequest,
  role: WorkspaceRole,
  actor: string,
): Promise<ApiResult<WorkbenchStateResponse>> {
  return requestJson<WorkbenchStateResponse>({
    path: `/api/v1/platform/workbench/actions/${actionId}/approve`,
    label: "remediation approval",
    method: "POST",
    body: payload,
    extraHeaders: workbenchHeaders(role, actor),
  });
}

export function workbenchResetDemo(
  role: WorkspaceRole,
  actor: string,
): Promise<ApiResult<WorkbenchStateResponse>> {
  return requestJson<WorkbenchStateResponse>({
    path: "/api/v1/platform/workbench/reset",
    label: "workbench reset",
    method: "POST",
    extraHeaders: workbenchHeaders(role, actor),
  });
}

export function fetchTelemetrySeries(options?: {
  signal?: AbortSignal;
  timeoutMs?: number;
}): Promise<ApiResult<TelemetrySeriesResponse>> {
  return requestJson<TelemetrySeriesResponse>({
    path: "/api/v1/platform/telemetry/series",
    label: "telemetry series",
    ...options,
  });
}

export function getTelemetryStreamUrl(count = 20, intervalMs = 900): string {
  return `${getApiBaseUrl()}/api/v1/platform/telemetry/stream?count=${count}&interval_ms=${intervalMs}`;
}

export function fetchMcpTools(options?: {
  signal?: AbortSignal;
  timeoutMs?: number;
}): Promise<ApiResult<McpToolsResponse>> {
  return requestJson<McpToolsResponse>({
    path: "/api/v1/platform/mcp/tools",
    label: "MCP tools catalog",
    ...options,
  });
}

export function runPromptInjectionRedteam(
  payload: RedTeamRequest,
  options?: { signal?: AbortSignal; timeoutMs?: number },
): Promise<ApiResult<RedTeamResponse>> {
  return requestJson<RedTeamResponse>({
    path: "/api/v1/platform/investigations/redteam",
    label: "prompt-injection red-team test",
    method: "POST",
    body: payload,
    ...options,
  });
}
