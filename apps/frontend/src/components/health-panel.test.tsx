import {
  act,
  render,
  renderHook,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HealthPanel } from "./health-panel";
import { useHealth } from "@/hooks/use-health";
import { ApiError, fetchHealth, type HealthResult } from "@/lib/api/client";

vi.mock("@/lib/api/client", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/lib/api/client")>()),
  fetchHealth: vi.fn(),
}));
const fetchMock = vi.mocked(fetchHealth);
const result = (): HealthResult => ({
  requestId: "48c30320-4fee-42c1-8ea2-dc189f84fa9e",
  health: {
    status: "ok",
    scope: "application",
    service: "Nielsen DataPulse API",
    version: "0.1.0",
    environment: "test",
    checked_at: new Date().toISOString(),
    checks: [{ name: "application", status: "ok" }],
  },
});

afterEach(() => {
  vi.useRealTimers();
  fetchMock.mockReset();
});

describe("health panel", () => {
  it("announces pending health without a green status", () => {
    fetchMock.mockImplementation(() => new Promise(() => {}));
    render(<HealthPanel />);
    expect(screen.getByRole("status")).toHaveTextContent("Checking connection");
    expect(
      screen.getByRole("button", { name: "Refresh application status" }),
    ).toBeDisabled();
  });
  it("shows live service details after validation", async () => {
    fetchMock.mockResolvedValue(result());
    render(<HealthPanel detailed />);
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Connected"),
    );
    expect(screen.getByText("Nielsen DataPulse API")).toBeInTheDocument();
    expect(screen.getByText("test")).toBeInTheDocument();
  });
  it("retries a failed check successfully", async () => {
    fetchMock.mockRejectedValueOnce(
      new ApiError("network_error", "Connection failed.", "request"),
    );
    fetchMock.mockResolvedValueOnce(result());
    const user = userEvent.setup();
    render(<HealthPanel />);
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Unavailable"),
    );
    await user.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Connected"),
    );
  });
  it("clears a previous successful status after a failed refresh", async () => {
    fetchMock.mockResolvedValueOnce(result());
    fetchMock.mockRejectedValueOnce(
      new ApiError("timeout", "The check timed out.", "request"),
    );
    const user = userEvent.setup();
    render(<HealthPanel />);
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Connected"),
    );
    await user.click(
      screen.getByRole("button", { name: "Refresh application status" }),
    );
    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Unavailable"),
    );
    expect(
      screen.queryByText("The application is ready to respond."),
    ).not.toBeInTheDocument();
  });
  it("pauses hidden polling, resumes on visibility, and cancels on unmount", async () => {
    vi.useFakeTimers();
    const visibility = vi
      .spyOn(document, "visibilityState", "get")
      .mockReturnValue("visible");
    fetchMock.mockResolvedValue(result());
    const { unmount } = renderHook(useHealth);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    visibility.mockReturnValue("hidden");
    act(() => document.dispatchEvent(new Event("visibilitychange")));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(30_000);
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    visibility.mockReturnValue("visible");
    await act(async () => {
      document.dispatchEvent(new Event("visibilitychange"));
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
    const signal = fetchMock.mock.calls[1][0]?.signal;
    unmount();
    expect(signal?.aborted).toBe(true);
    await vi.advanceTimersByTimeAsync(30_000);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
