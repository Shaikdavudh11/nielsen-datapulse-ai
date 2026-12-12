import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  fetchHealth,
  fetchPlatformOverview,
  runInvestigation,
  simulatePipeline,
  simulateRemediation,
} from "./client";
import { parseApiBaseUrl } from "./config";

const requestId = "48c30320-4fee-42c1-8ea2-dc189f84fa9e";
const healthy = () => ({
  status: "ok",
  service: "Nielsen DataPulse API",
  version: "0.1.0",
  environment: "test",
  checked_at: new Date().toISOString(),
  scope: "application",
  checks: [{ name: "application", status: "ok" }],
});
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json", "x-request-id": requestId },
  });

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.useRealTimers();
});

describe("API configuration", () => {
  it.each([
    "https://user:password@example.com",
    "javascript:alert(1)",
    "http://localhost:8000/api",
    "https://example.com?token=value",
    "https://example.com#fragment",
    "",
    "not-a-url",
  ])("rejects invalid origin %s without echoing it", (value) => {
    expect(() => parseApiBaseUrl(value)).toThrow(
      "NEXT_PUBLIC_API_BASE_URL must be an HTTP(S) origin",
    );
  });
  it("normalises a valid origin", () =>
    expect(parseApiBaseUrl("http://127.0.0.1:8000/")).toBe(
      "http://127.0.0.1:8000",
    ));
});

describe("health API client", () => {
  it("validates a real-shaped response and sends a correlation ID without credentials", async () => {
    const fetch = vi.fn().mockResolvedValue(json(healthy()));
    vi.stubGlobal("fetch", fetch);
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:9000");
    const result = await fetchHealth();
    expect(result.requestId).toBe(requestId);
    expect(result.health.scope).toBe("application");
    expect(fetch).toHaveBeenCalledWith(
      "http://127.0.0.1:9000/api/v1/health",
      expect.objectContaining({
        credentials: "omit",
        cache: "no-store",
        headers: expect.objectContaining({
          "X-Request-ID": expect.any(String),
        }),
      }),
    );
  });
  it.each([
    null,
    {},
    { status: "ok" },
    { ...healthy(), checks: [] },
    { ...healthy(), scope: "database" },
    { ...healthy(), checked_at: "not-a-date" },
    { ...healthy(), environment: ["test"] },
    { ...healthy(), version: "" },
  ])("rejects malformed health payload %#", async (body) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(body)));
    await expect(fetchHealth()).rejects.toMatchObject({
      code: "invalid_response",
    });
  });
  it("does not accept a stale success as healthy", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        json({
          ...healthy(),
          checked_at: new Date(Date.now() - 120_000).toISOString(),
        }),
      ),
    );
    await expect(fetchHealth()).rejects.toMatchObject({
      code: "stale_response",
    });
  });
  it("normalises a readiness error without displaying arbitrary server text", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          json({ error: { code: "not_ready", message: "secret-canary" } }, 503),
        ),
    );
    try {
      await fetchHealth();
      throw new Error("Expected failure");
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      expect(error).toMatchObject({
        code: "not_ready",
        status: 503,
        requestId,
      });
      expect(String(error)).not.toContain("secret-canary");
    }
  });
  it("normalises network errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("secret-canary")),
    );
    await expect(fetchHealth()).rejects.toMatchObject({
      code: "network_error",
    });
  });
  it("rejects non-JSON responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("<html>unavailable</html>")),
    );
    await expect(fetchHealth()).rejects.toMatchObject({
      code: "invalid_response",
    });
  });
  it("times out and aborts an unresponsive fetch", async () => {
    vi.useFakeTimers();
    vi.stubGlobal(
      "fetch",
      vi.fn(
        (_url, options: RequestInit) =>
          new Promise((_resolve, reject) => {
            options.signal?.addEventListener("abort", () =>
              reject(new DOMException("Aborted", "AbortError")),
            );
          }),
      ),
    );
    const assertion = expect(
      fetchHealth({ timeoutMs: 10 }),
    ).rejects.toMatchObject({ code: "timeout" });
    await vi.advanceTimersByTimeAsync(10);
    await assertion;
  });
  it("cancels immediately when the caller has already aborted", async () => {
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    const controller = new AbortController();
    controller.abort();
    await expect(
      fetchHealth({ signal: controller.signal }),
    ).rejects.toMatchObject({ code: "cancelled" });
    expect(fetch).not.toHaveBeenCalled();
  });
});

const platformOverview = () => ({
  generated_at: new Date().toISOString(),
  source: "demo",
  disclosure: "Demo evidence only.",
  capabilities: [
    {
      key: "pipeline.health",
      label: "Pipeline health",
      status: "implemented",
      detail: "Rules evaluate evidence.",
    },
  ],
  pipeline: {
    group: "platform-demo",
    observed_at: new Date().toISOString(),
    status: "degraded",
    consumer_running: true,
    consumer_lag: 1260,
    freshness_seconds: 420,
    completeness: 0.91,
    stored_in_window: 42,
    rule_results: [{ rule: "consumer_lag", status: "breached" }],
  },
  incidents: {
    open_count: 1,
    critical_count: 1,
    warning_count: 0,
    rules: ["consumer_lag"],
    downstream_components: ["etl"],
    analysis: { assessment: "partial", ranked_causes: [] },
  },
  remediation: [],
  reports: {
    generated_at: new Date().toISOString(),
    report_count: 4,
    report_titles: ["Pipeline Health Report"],
    simulated_finops: true,
    cost_summary: "Simulated estimate only; not an actual AWS bill.",
  },
  failure_evaluation: {
    generated_at: new Date().toISOString(),
    scenario_count: 15,
    detected_count: 15,
    diagnosis_accuracy_rate: 0.8,
    downstream_impact_accuracy_rate: 0.9,
    remediation_success_count: 1,
    recovery_verified_count: 1,
    false_positives_total: 0,
    scenarios: ["Kafka consumer stops"],
  },
});

describe("platform overview API client", () => {
  it("loads the implemented feature overview without credentials", async () => {
    const fetch = vi.fn().mockResolvedValue(json(platformOverview()));
    vi.stubGlobal("fetch", fetch);
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:9000");
    const result = await fetchPlatformOverview();
    expect(result.requestId).toBe(requestId);
    expect(result.overview.failure_evaluation.scenario_count).toBe(15);
    expect(fetch).toHaveBeenCalledWith(
      "http://127.0.0.1:9000/api/v1/platform/overview",
      expect.objectContaining({
        credentials: "omit",
        cache: "no-store",
      }),
    );
  });

  it("rejects malformed overview payloads", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json({ source: "demo" })));
    await expect(fetchPlatformOverview()).rejects.toMatchObject({
      code: "invalid_response",
    });
  });

  it("posts simulation and investigation payloads with JSON headers and no credentials", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(json({ preset: "healthy" }))
      .mockResolvedValueOnce(json({ scenario: "consumer-oom" }))
      .mockResolvedValueOnce(json({ outcome: "verified" }));
    vi.stubGlobal("fetch", fetch);
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:9000");

    await simulatePipeline({ preset: "healthy" });
    await runInvestigation({
      scenario: "consumer-oom",
      question: "Why did ETL fail?",
    });
    await simulateRemediation({
      action: "restart_workload",
      target: "consumer",
    });

    expect(fetch).toHaveBeenNthCalledWith(
      1,
      "http://127.0.0.1:9000/api/v1/platform/pipelines/simulate",
      expect.objectContaining({ method: "POST", credentials: "omit" }),
    );
    expect(fetch).toHaveBeenNthCalledWith(
      2,
      "http://127.0.0.1:9000/api/v1/platform/investigate",
      expect.objectContaining({ method: "POST", credentials: "omit" }),
    );
    expect(fetch).toHaveBeenNthCalledWith(
      3,
      "http://127.0.0.1:9000/api/v1/platform/remediation/simulate",
      expect.objectContaining({ method: "POST", credentials: "omit" }),
    );
  });
});
