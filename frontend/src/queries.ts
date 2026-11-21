// TanStack Query hooks — query key factory, queries, and mutations.

import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import * as api from "./api";

// ---------------------------------------------------------------------------
// Query key factory — hierarchical keys for cache identity
// ---------------------------------------------------------------------------

export const queryKeys = {
  systemInfo: ["system-info"] as const,
  rustInfo: ["rust-info"] as const,
} as const;

// ---------------------------------------------------------------------------
// Queries — read-only data fetched automatically
// ---------------------------------------------------------------------------

/** Rust core availability info. Does not change during app lifetime. */
export function useRustInfo() {
  return useQuery({
    queryKey: queryKeys.rustInfo,
    queryFn: api.fetchRustInfo,
    staleTime: Infinity,
  });
}

/** System info. Does not change during app lifetime. */
export function useSystemInfo() {
  return useQuery({
    queryKey: queryKeys.systemInfo,
    queryFn: api.fetchSystemInfo,
    staleTime: Infinity,
  });
}

// ---------------------------------------------------------------------------
// pywebview state — push-based updates from Python via window.pywebview.state
// ---------------------------------------------------------------------------

/**
 * Listen for state changes pushed from Python via `pywebview.state`.
 * Fires `change` events with `event.detail = { key, value }`.
 *
 * Must be used after `pywebviewready` (App is gated behind usePywebViewReady).
 */
export function usePywebViewState() {
  const [state, setState] = useState<Record<string, unknown>>({});

  useEffect(() => {
    const pywebviewState = window.pywebview?.state;
    if (!pywebviewState) return;

    const handler = (e: Event) => {
      const detail = (e as CustomEvent<{ key: string; value: unknown }>).detail;
      if (detail) {
        setState((prev) => ({ ...prev, [detail.key]: detail.value }));
      }
    };

    pywebviewState.addEventListener("change", handler);
    return () => pywebviewState.removeEventListener("change", handler);
  }, []);

  return state;
}

/** Get greeting message (increments counter on backend). */
export function useGetMessage() {
  return useMutation({ mutationFn: api.fetchMessage });
}

/** Analyze text for word/character/line statistics. */
export function useAnalyzeText() {
  return useMutation({ mutationFn: api.analyzeText });
}

/** Calculate nth Fibonacci number. */
export function useCalculateFibonacci() {
  return useMutation({ mutationFn: api.calculateFibonacci });
}

/** Calculate statistics for a list of numbers. */
export function useCalculateStats() {
  return useMutation({ mutationFn: api.calculateStats });
}

/** Show a system tray notification. */
export function useShowNotification() {
  return useMutation({ mutationFn: api.sendNotification });
}

/** Close the application window. */
export function useCloseApp() {
  return useMutation({ mutationFn: api.closeApp });
}
