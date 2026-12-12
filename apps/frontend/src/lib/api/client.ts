import { getApiBaseUrl } from "./config";
import type { components } from "./schema";

export type HealthResponse = components["schemas"]["HealthResponse"];
export type PlatformOverviewResponse =
  components["schemas"]["PlatformOverviewResponse"];
export type HealthResult = { health: HealthResponse; requestId: string };
export type PlatformOverviewResult = {
  overview: PlatformOverviewResponse;
  requestId: string;
};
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

export async function fetchHealth({
  signal,
  timeoutMs = 5000,
}: { signal?: AbortSignal; timeoutMs?: number } = {}): Promise<HealthResult> {
  const requestId = crypto.randomUUID();
  const controller = new AbortController();
  let timedOut = false;
  const cancel = () => controller.abort();
  if (signal?.aborted)
    throw new ApiError("cancelled", "The check was cancelled.", requestId);
  signal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  try {
    const response = await fetch(`${getApiBaseUrl()}/api/v1/health`, {
      signal: controller.signal,
      cache: "no-store",
      mode: "cors",
      credentials: "omit",
      headers: { Accept: "application/json", "X-Request-ID": requestId },
    });
    const returnedId = response.headers.get("X-Request-ID");
    const correlation =
      returnedId && uuidPattern.test(returnedId) ? returnedId : requestId;
    const contentType = response.headers.get("content-type") ?? "";
    if (!contentType.toLowerCase().includes("application/json")) {
      throw new ApiError(
        "invalid_response",
        "The application returned an unreadable response.",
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
        "The application returned an unreadable response.",
        correlation,
        response.status,
      );
    }
    if (!response.ok) {
      const notReady =
        isRecord(data) &&
        isRecord(data.error) &&
        data.error.code === "not_ready";
      throw new ApiError(
        notReady ? "not_ready" : "http_error",
        notReady
          ? "The application is starting or stopping. Try again shortly."
          : "The application could not complete the check.",
        correlation,
        response.status,
      );
    }
    if (!isHealthResponse(data))
      throw new ApiError(
        "invalid_response",
        "The health response did not match the expected format.",
        correlation,
        response.status,
      );
    if (Math.abs(Date.now() - Date.parse(data.checked_at)) > 60_000) {
      throw new ApiError(
        "stale_response",
        "The check timestamp is out of date. Confirm the application clock and try again.",
        correlation,
      );
    }
    return { health: data, requestId: correlation };
  } catch (error) {
    if (timedOut)
      throw new ApiError(
        "timeout",
        "The application took too long to respond.",
        requestId,
      );
    if (signal?.aborted)
      throw new ApiError("cancelled", "The check was cancelled.", requestId);
    if (error instanceof ApiError) throw error;
    throw new ApiError(
      "network_error",
      "We couldn’t reach the application. Check that it is running, then try again.",
      requestId,
    );
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", cancel);
  }
}

export async function fetchPlatformOverview({
  signal,
  timeoutMs = 5000,
}: {
  signal?: AbortSignal;
  timeoutMs?: number;
} = {}): Promise<PlatformOverviewResult> {
  const requestId = crypto.randomUUID();
  const controller = new AbortController();
  let timedOut = false;
  const cancel = () => controller.abort();
  if (signal?.aborted)
    throw new ApiError("cancelled", "The request was cancelled.", requestId);
  signal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  try {
    const response = await fetch(
      `${getApiBaseUrl()}/api/v1/platform/overview`,
      {
        signal: controller.signal,
        cache: "no-store",
        mode: "cors",
        credentials: "omit",
        headers: { Accept: "application/json", "X-Request-ID": requestId },
      },
    );
    const returnedId = response.headers.get("X-Request-ID");
    const correlation =
      returnedId && uuidPattern.test(returnedId) ? returnedId : requestId;
    const contentType = response.headers.get("content-type") ?? "";
    if (!contentType.toLowerCase().includes("application/json")) {
      throw new ApiError(
        "invalid_response",
        "The platform overview returned an unreadable response.",
        correlation,
        response.status,
      );
    }
    const data: unknown = await response.json();
    if (!response.ok) {
      throw new ApiError(
        "http_error",
        "The platform overview could not be loaded.",
        correlation,
        response.status,
      );
    }
    if (!isPlatformOverviewResponse(data)) {
      throw new ApiError(
        "invalid_response",
        "The platform overview did not match the expected format.",
        correlation,
        response.status,
      );
    }
    return { overview: data, requestId: correlation };
  } catch (error) {
    if (timedOut)
      throw new ApiError(
        "timeout",
        "The platform overview took too long to respond.",
        requestId,
      );
    if (signal?.aborted)
      throw new ApiError("cancelled", "The request was cancelled.", requestId);
    if (error instanceof ApiError) throw error;
    throw new ApiError(
      "network_error",
      "We couldn’t reach the platform overview. Check that the API is running, then try again.",
      requestId,
    );
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", cancel);
  }
}
