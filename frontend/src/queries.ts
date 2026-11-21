// TanStack Query hooks — query key factory, queries, and mutations.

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
// Mutations — user-triggered actions with side effects
// ---------------------------------------------------------------------------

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
