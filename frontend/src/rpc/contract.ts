/**
 * oRPC contract — mirrors the Python Api class exactly.
 *
 * Procedure names are snake_case and match the pywebview.api methods 1:1
 * (orpc.get_message() → window.pywebview.api.get_message(...)), so the
 * PywebviewLink resolves them by the last path segment alone.
 * Input/output shapes mirror the pydantic request/response models under
 * src/domain/models — outputs use Python model_dump() keys (snake_case),
 * including the extra fields the Rust backend may add.
 */

import { asyncIteratorObject, oc } from "@orpc/contract";
import { z } from "zod";

// ─── Shared output schemas ─────────────────────────────────────────────────────

const BackendType = z.string();

const MessageOutput = z.object({
  message: z.string(),
  timestamp: z.string(),
  backend: BackendType,
  count: z.number().int(),
  state: z.record(z.string(), z.unknown()).nullable().optional(),
});

const TextAnalysisOutput = z.object({
  analysis: z.object({
    characters: z.number().int(),
    words: z.number().int(),
    lines: z.number().int(),
    // Rust backend may include these; Python backend does not
    unique_words: z.number().optional(),
    avg_word_length: z.number().optional(),
  }),
  backend: BackendType,
});

const FibonacciOutput = z.object({
  result: z.number().int(),
  time_ms: z.number(),
  backend: BackendType,
});

const StatisticsOutput = z.object({
  stats: z.object({
    count: z.number().int(),
    mean: z.number(),
    stdev: z.number(),
    // Rust wrapper may include these; Python model does not
    sum: z.number().optional(),
    min: z.number().optional(),
    max: z.number().optional(),
  }),
  backend: BackendType,
});

const SystemInfoOutput = z.object({
  os: z.string(),
  arch: z.string(),
  python_version: z.string().nullable().optional(),
});

const RustInfoOutput = z.object({
  available: z.boolean(),
  version: z
    .object({
      version: z.string(),
      rust_edition: z.string(),
      pyo3_version: z.string(),
      features: z.array(z.string()),
    })
    .nullable()
    .optional(),
  error: z.string().nullable().optional(),
});

const NotificationOutput = z.object({
  success: z.boolean(),
});

const CounterOutput = z.object({
  count: z.number().int(),
  // Rust backend returns a state snapshot; Python fallback returns null
  state: z.record(z.string(), z.unknown()).nullable().optional(),
  backend: BackendType,
});

// ─── Procedures ────────────────────────────────────────────────────────────────

/** Greeting message; read-only — reports the current counter value. */
const get_message = oc.output(MessageOutput);

/** Advances the click counter; returns the new value and state snapshot. */
const increment_counter = oc.output(CounterOutput);

/** Text statistics for the input string. */
const analyze_text = oc
  .input(z.object({ text: z.string().min(1) }))
  .output(TextAnalysisOutput);

/** nth Fibonacci number with computation timing. */
const calculate_fibonacci = oc
  .input(z.object({ n: z.number().int().min(0).max(93) }))
  .output(FibonacciOutput);

/** Mean / stdev statistics for a list of numbers. */
const calculate_stats = oc
  .input(z.object({ numbers: z.array(z.number()) }))
  .output(StatisticsOutput);

/** OS, architecture, and Python version of the host. */
const get_system_info = oc.output(SystemInfoOutput);

/** Rust core availability and version details. */
const get_rust_info = oc.output(RustInfoOutput);

/** Live counter value, yielded once for every backend increment.
 *
 * Python returns {"$orpc": "subscription", "id"}; the link converts it into an
 * AsyncIterator<number>. The current counter is replayed as the first
 * frame after readiness; later frames are published by CounterBroadcaster
 * each time increment_counter() advances the backend counter.
 */
const watch_counter = oc.output(asyncIteratorObject(z.number().int()));

/** Shows a tray-icon notification for the message. */
const show_notification = oc
  .input(z.object({ message: z.string().min(1) }))
  .output(NotificationOutput);

/** Closes the application window. */
const close_app = oc.output(z.void());

// ─── Contract ──────────────────────────────────────────────────────────────────

export const contract = {
  get_message,
  increment_counter,
  analyze_text,
  calculate_fibonacci,
  calculate_stats,
  get_system_info,
  get_rust_info,
  watch_counter,
  show_notification,
  close_app,
};
