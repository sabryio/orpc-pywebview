// TanStack Query hooks — queries and mutations over the oRPC contract.
//
// Option builders come from the @orpc/tanstack-query router utils derived
// from the oRPC client (see ./rpc), so query keys, mutation keys, input
// types, and output types all trace back to src/rpc/contract.ts. Streaming
// procedures (async iterables) are consumed directly in App.tsx via
// `for await`, like the hello-world app — not through query hooks.

import { useMutation, useQuery } from "@tanstack/react-query";

import { orpc } from "./rpc";

// ---------------------------------------------------------------------------
// Queries — read-only data fetched automatically
// ---------------------------------------------------------------------------

/** Rust core availability info. Does not change during app lifetime. */
export function useRustInfo() {
  return useQuery(orpc.get_rust_info.queryOptions({ staleTime: Infinity }));
}

/** System info. Does not change during app lifetime. */
export function useSystemInfo() {
  return useQuery(orpc.get_system_info.queryOptions({ staleTime: Infinity }));
}

// ---------------------------------------------------------------------------
// Mutations — procedures invoked on demand
// ---------------------------------------------------------------------------

/** Get greeting message (read-only; does not touch the counter). */
export function useGetMessage() {
  return useMutation(orpc.get_message.mutationOptions());
}

/** Increment the backend click counter and return the new value. */
export function useIncrementCounter() {
  return useMutation(orpc.increment_counter.mutationOptions());
}

/** Analyze text for word/character/line statistics. */
export function useAnalyzeText() {
  return useMutation(orpc.analyze_text.mutationOptions());
}

/** Calculate nth Fibonacci number. */
export function useCalculateFibonacci() {
  return useMutation(orpc.calculate_fibonacci.mutationOptions());
}

/** Calculate statistics for a list of numbers. */
export function useCalculateStats() {
  return useMutation(orpc.calculate_stats.mutationOptions());
}

/** Show a system tray notification. */
export function useShowNotification() {
  return useMutation(orpc.show_notification.mutationOptions());
}

/** Close the application window. */
export function useCloseApp() {
  return useMutation(orpc.close_app.mutationOptions());
}
