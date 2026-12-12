"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, fetchHealth, type HealthResult } from "@/lib/api/client";

export type HealthState =
  | { status: "checking" }
  | { status: "healthy"; result: HealthResult }
  | { status: "unavailable"; error: ApiError; attemptedAt: string };

export function useHealth() {
  const [state, setState] = useState<HealthState>({ status: "checking" });
  const active = useRef<AbortController | null>(null);
  const refresh = useCallback(async () => {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setState({ status: "checking" });
    try {
      const result = await fetchHealth({ signal: controller.signal });
      if (!controller.signal.aborted) setState({ status: "healthy", result });
    } catch (error) {
      if (controller.signal.aborted) return;
      const failure =
        error instanceof ApiError
          ? error
          : new ApiError(
              "network_error",
              "The application could not be reached.",
              "unavailable",
            );
      setState({
        status: "unavailable",
        error: failure,
        attemptedAt: new Date().toISOString(),
      });
    }
  }, []);

  useEffect(() => {
    const checkIfVisible = () => {
      if (document.visibilityState === "visible") void refresh();
    };
    const initial = setTimeout(checkIfVisible, 0);
    const interval = setInterval(checkIfVisible, 30_000);
    const onVisibility = () => {
      if (document.visibilityState === "hidden") active.current?.abort();
      else void refresh();
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      clearTimeout(initial);
      clearInterval(interval);
      active.current?.abort();
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [refresh]);

  return { state, refresh };
}
