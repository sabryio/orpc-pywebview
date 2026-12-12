/**
 * PywebviewLink — generic oRPC ClientLink for window.pywebview.api.
 *
 * ── Regular (request/response) procedures ──────────────────────────────────
 * Awaits window.pywebview.api[methodName](input) and returns the result.
 * Python methods that accept no input should handle `payload=None`.
 *
 * ── Streaming (subscription) procedures ────────────────────────────────────
 * When the Python method returns { "__sub__": "<id>" } the link treats the
 * call as a subscription and returns an AsyncIteratorClass.
 *
 * Frames arrive over pywebview's shared state channel (pywebview 6+):
 * Python assigns window.state.orpc_frame = <dict>, which propagates to the
 * pywebview.state proxy in JS and fires a "change" CustomEvent on it.
 * Envelope shape:
 *   { "id": "<sub_id>", "frame": <frame_object> }
 * Frame shapes:
 *   { event: "message", data: <any> }    — a yielded value
 *   { event: "error",   data: <string> } — an error (message string)
 *   { event: "close" }                   — normal stream completion
 *
 * JS-side cancellation:
 *   The iterator's return() calls window.pywebview.api.sub_cancel("<id>")
 *   so Python can stop producing frames. sub_cancel is optional; if absent,
 *   frames for cancelled subscriptions are silently dropped. (The name must
 *   not start with an underscore — pywebview does not expose such methods.)
 *
 * Readiness handshake:
 *   Right after installing its frame handler, the link calls
 *   window.pywebview.api.sub_ready("<id>"). Python workers block in
 *   hub.wait_ready(topic) until that call arrives, so no frame is published
 *   before the consumer exists — early frames are never dropped.
 *
 * State keys other than the frame key are none of this link's business —
 * apps subscribe to their own keys via ../pywebview-state, which stays
 * domain-neutral. All window access uses the ambient Window.pywebview
 * declaration from src/pywebview.d.ts.
 *
 * This module has no dependency on HTTP, SSE, or any application domain.
 */

import { AsyncIteratorClass } from "@orpc/client";
import type { ClientContext, ClientLink, ClientOptions } from "@orpc/client";

import { onStateChange } from "../pywebview-state";

// ─── Subscription frame protocol ──────────────────────────────────────────────

type Frame =
  | { event: "message"; data: unknown }
  | { event: "error"; data: string }
  | { event: "close" };

/** Discriminant returned by Python to signal a streaming procedure. */
const SUB_KEY = "__sub__";

/** State key carrying the frame envelope. Part of the link protocol. */
const STATE_FRAME_KEY = "orpc_frame";

/** Method name on pywebview.api used to cancel a subscription from JS. */
const CANCEL_METHOD = "sub_cancel";

/**
 * Method name on pywebview.api used to confirm the frame handler is live.
 * Called right after subscribing so Python's worker publishes only once the
 * stream consumer exists — otherwise the first frame(s) can be missed.
 */
const READY_METHOD = "sub_ready";

/** Convenience alias derived from the ambient declaration. */
type PywebviewApi = NonNullable<Window["pywebview"]>["api"];

/** Envelope Python writes to state.orpc_frame for each pushed frame. */
interface FrameEnvelope {
  id?: string;
  frame?: Frame;
}

// ─── Subscription builder ──────────────────────────────────────────────────────

function buildSubscription(
  id: string,
  signal: AbortSignal | undefined,
  api: PywebviewApi,
): AsyncIteratorClass<unknown, unknown, unknown> {
  // Pending items for the iterator to consume.
  const queue: Array<IteratorResult<unknown, unknown>> = [];
  // Pending errors to throw on the next next() call.
  const errors: unknown[] = [];
  // Set to true once the stream ends (close/error) or is cancelled.
  let closed = false;
  // Resolve function of the Promise the iterator is currently awaiting.
  let notify: (() => void) | null = null;

  const wake = () => {
    notify?.();
    notify = null;
  };

  // Subscribe to the shared state channel; route envelopes for this sub_id.
  const unsubscribe = onStateChange(STATE_FRAME_KEY, (value) => {
    if (closed) return;
    const envelope = value as FrameEnvelope | null;
    if (!envelope || envelope.id !== id || !envelope.frame) return;
    const frame = envelope.frame;

    switch (frame.event) {
      case "message":
        queue.push({ done: false, value: frame.data });
        wake();
        break;
      case "error":
        errors.push(new Error(frame.data));
        closed = true;
        // Python already dropped the subscription with this frame, so only the
        // local state listener has to go; without this it leaks for good.
        unsubscribe();
        wake();
        break;
      case "close":
        queue.push({ done: true, value: undefined });
        closed = true;
        unsubscribe();
        wake();
        break;
    }
  });

  // Readiness handshake: tell Python the frame handler is installed so the
  // worker starts publishing only now. Without this, the first frame(s) can
  // be written to state before this subscription exists and get lost.
  // Optional method: a bridge without sub_ready must not throw here, so the
  // call is wrapped in Promise.resolve before .catch is attached.
  void Promise.resolve(api[READY_METHOD]?.(id)).catch(() => {
    // ignore; best-effort — workers fall back to wait_ready timeout
  });

  /** Called once — on exhaustion, error, or external cancellation. */
  const cleanup = (): void => {
    if (closed) return;
    closed = true;
    unsubscribe();
    wake(); // unblock any suspended next() call

    // Tell Python to stop producing frames.
    void Promise.resolve(api[CANCEL_METHOD]?.(id)).catch(() => {
      // ignore; best-effort cleanup
    });
  };

  // Honour AbortSignal (e.g. from React Query unmount).
  signal?.addEventListener("abort", cleanup, { once: true });

  return new AsyncIteratorClass(
    // next() — called sequentially by AsyncIteratorClass (never concurrent)
    async (): Promise<IteratorResult<unknown, unknown>> => {
      if (errors.length > 0) {
        closed = true;
        throw errors.shift();
      }
      if (queue.length > 0) return queue.shift()!;

      while (queue.length === 0 && errors.length === 0 && !closed) {
        await new Promise<void>((resolve) => {
          notify = resolve;
        });
      }

      if (errors.length > 0) {
        closed = true;
        throw errors.shift();
      }
      if (queue.length > 0) return queue.shift()!;

      return { done: true, value: undefined };
    },
    // cleanup() — called by AsyncIteratorClass after done/error/return()
    async () => cleanup(),
  );
}

// ─── PywebviewLink ─────────────────────────────────────────────────────────────

export class PywebviewLink implements ClientLink<ClientContext> {
  async call(
    path: string[],
    input: unknown,
    options: ClientOptions<ClientContext>,
  ): Promise<unknown> {
    const api = window.pywebview?.api;
    if (!api) {
      throw new Error(
        "pywebview is not ready — window.pywebview.api is not available yet.",
      );
    }

    // Bridge methods are always top-level; use the last path segment.
    const methodName = path.at(-1);
    if (!methodName || typeof api[methodName] !== "function") {
      throw new Error(`pywebview.api has no method "${String(methodName)}".`);
    }

    // Call the Python method. void procedures pass no argument.
    const result =
      input == null ? await api[methodName]() : await api[methodName](input);

    // Detect subscription descriptor: { "__sub__": "<id>" }
    if (
      result !== null &&
      typeof result === "object" &&
      SUB_KEY in (result as object) &&
      typeof (result as Record<string, unknown>)[SUB_KEY] === "string"
    ) {
      const id = (result as Record<string, unknown>)[SUB_KEY] as string;
      return buildSubscription(id, options.signal, api);
    }

    return result;
  }
}
