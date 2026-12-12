"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ApiError,
  fetchPlatformOverview,
  type PlatformOverviewResponse,
} from "@/lib/api/client";

type OverviewState =
  | { status: "loading" }
  | { status: "ready"; overview: PlatformOverviewResponse; requestId: string }
  | { status: "unavailable"; error: ApiError; attemptedAt: string };

export function usePlatformOverview() {
  const [state, setState] = useState<OverviewState>({ status: "loading" });
  const load = useCallback(async (signal?: AbortSignal, showLoading = true) => {
    if (showLoading) setState({ status: "loading" });
    try {
      const result = await fetchPlatformOverview({ signal });
      setState({
        status: "ready",
        overview: result.overview,
        requestId: result.requestId,
      });
    } catch (error) {
      if (signal?.aborted) return;
      setState({
        status: "unavailable",
        error:
          error instanceof ApiError
            ? error
            : new ApiError(
                "network_error",
                "The platform overview could not be loaded.",
                crypto.randomUUID(),
              ),
        attemptedAt: new Date().toISOString(),
      });
    }
  }, []);
  const refresh = useCallback(() => load(undefined, true), [load]);

  useEffect(() => {
    const controller = new AbortController();
    fetchPlatformOverview({ signal: controller.signal })
      .then((result) => {
        setState({
          status: "ready",
          overview: result.overview,
          requestId: result.requestId,
        });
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
                  "The platform overview could not be loaded.",
                  crypto.randomUUID(),
                ),
          attemptedAt: new Date().toISOString(),
        });
      });
    return () => controller.abort();
  }, []);

  return { state, refresh };
}
