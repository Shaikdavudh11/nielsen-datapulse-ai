import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, fetchHealth } from "./client";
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
