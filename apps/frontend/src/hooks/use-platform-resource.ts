"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, type ApiResult } from "@/lib/api/client";

export type ResourceState<T> =
  | { status: "loading" }
  | { status: "ready"; data: T; requestId: string }
  | { status: "unavailable"; error: ApiError; attemptedAt: string };

export function usePlatformResource<T>(
  fetcher: (options: { signal?: AbortSignal }) => Promise<ApiResult<T>>,
  fallbackMessage: string,
) {
  const [state, setState] = useState<ResourceState<T>>({ status: "loading" });
  const fetcherRef = useRef(fetcher);
  useEffect(() => {
    fetcherRef.current = fetcher;
  }, [fetcher]);

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setState({ status: "loading" });
      try {
        const result = await fetcherRef.current({ signal });
        setState({
          status: "ready",
          data: result.data,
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
                  fallbackMessage,
                  crypto.randomUUID(),
                ),
          attemptedAt: new Date().toISOString(),
        });
      }
    },
    [fallbackMessage],
  );

  useEffect(() => {
    const controller = new AbortController();
    fetcherRef
      .current({ signal: controller.signal })
      .then((result) => {
        setState({
          status: "ready",
          data: result.data,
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
                  fallbackMessage,
                  crypto.randomUUID(),
                ),
          attemptedAt: new Date().toISOString(),
        });
      });
    return () => controller.abort();
  }, [fallbackMessage]);

  const refresh = useCallback(() => load(), [load]);
  return { state, refresh };
}
