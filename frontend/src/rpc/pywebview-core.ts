/**
 * Transport core for the pywebview oRPC link — no imports, no globals.
 *
 * Everything that decides *how* a call reaches Python and *how* stream frames
 * are routed lives here, driven entirely through the injected options below.
 * `link.ts` is the thin adapter that wires this core to `@orpc/client` and to
 * pywebview's `window`; this file stays runnable under plain `node --test`.
 *
 * Protocol (mirrored by the `orpc_bridge` Python package):
 *
 *   call        api[method](input) → value, or {"$orpc": "subscription", "id": "<id>"}
 *   envelope    window.state[frameStateKey] = {id, seq, frame}
 *   frames      {event:"message", data} | {event:"error", data} | {event:"close"}
 *   handshake   api[readyMethod](id)   — handler installed, start publishing
 *   cancel      api[cancelMethod](id)  — consumer gone, stop publishing
 */

/** The pywebview API object: one async function per exposed Python method. */
export interface BridgeApi {
  [method: string]: (...args: unknown[]) => Promise<unknown>;
}

export type StateUnsubscribe = () => void;

/** Subscribes to one `pywebview.state` key; returns an unsubscribe function. */
export type SubscribeState = (
  key: string,
  listener: (value: unknown) => void,
) => StateUnsubscribe;

/** Maps an oRPC procedure path to a bridge method name. */
export type MethodResolver = (path: string[], api: BridgeApi) => string;

export interface RetryPolicy {
  /** Extra attempts after the first one. Default 2. */
  attempts?: number;
  /** Delay between attempts in milliseconds. Default 100. */
  delayMs?: number;
}

/**
 * How a subscription descriptor is recognised.
 *
 * The descriptor is namespaced (`{"$orpc": "subscription", "id": "<id>"}`) so a
 * procedure can never be mistaken for a stream because its own payload happens
 * to contain a marker key. That namespaced shape is the only accepted one: a
 * result carrying the removed `{"__sub__": "<id>"}` marker, or a `$orpc` value
 * other than `"subscription"`, is rejected with a `BridgeProtocolError` instead
 * of being silently passed on as an ordinary value.
 */
export interface DescriptorShape {
  subKey?: string;
  subValue?: string;
}

/** Reported when the sequence numbers of a stream skip a frame. */
export interface FrameGap {
  streamId: string;
  expected: number;
  received: number;
}

export interface LinkOptions extends DescriptorShape {
  /** Where the pywebview API object comes from. */
  getApi?: () => BridgeApi | undefined;
  /** Procedure path → bridge method name. */
  resolveMethod?: MethodResolver;
  /** State-key subscription primitive (pywebview's shared state). */
  subscribeState?: SubscribeState;
  /** State key carrying frame envelopes. Default `orpc_frame`. */
  frameStateKey?: string;
  /** Readiness method name, or null to skip the handshake. Default `sub_ready`. */
  readyMethod?: string | null;
  /** Cancellation method name, or null to disable it. Default `sub_cancel`. */
  cancelMethod?: string | null;
  /** Reject a regular call after this many ms. 0 (default) waits forever. */
  callTimeoutMs?: number;
  /**
   * Reject a stream that neither confirms readiness nor yields a frame within
   * this many ms. 0 disables the guard. Default 15000.
   */
  streamReadyTimeoutMs?: number;
  /** Retry a call made before pywebview injected the API. */
  retry?: RetryPolicy | false;
  /** Buffered frames allowed for a slow consumer before the stream errors. */
  maxBufferedFrames?: number;
  /** Called when frames are missing; default logs a warning. */
  onFrameGap?: (gap: FrameGap) => void;
}

export const DEFAULT_LINK_OPTIONS = {
  frameStateKey: "orpc_frame",
  subKey: "$orpc",
  subValue: "subscription",
  readyMethod: "sub_ready",
  cancelMethod: "sub_cancel",
  callTimeoutMs: 0,
  streamReadyTimeoutMs: 15_000,
  maxBufferedFrames: 1024,
  retry: { attempts: 2, delayMs: 100 },
} as const;

/** Thrown when `window.pywebview.api` is not available yet. */
export class BridgeNotReadyError extends Error {
  constructor(message = "pywebview is not ready — window.pywebview.api is not available yet.") {
    super(message);
    this.name = "BridgeNotReadyError";
  }
}

/** Thrown when a call or a stream handshake exceeds its configured timeout. */
export class BridgeTimeoutError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "BridgeTimeoutError";
  }
}

/** Thrown when a procedure name cannot be resolved to a bridge method. */
export class BridgeMethodError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "BridgeMethodError";
  }
}

/** Thrown when a procedure result uses a subscription shape the protocol does not accept. */
export class BridgeProtocolError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "BridgeProtocolError";
  }
}

type Frame =
  | { event: "message"; data: unknown }
  | { event: "error"; data: string }
  | { event: "close" };

interface FrameEnvelope {
  id?: string;
  seq?: number;
  frame?: Frame;
}

/**
 * Resolves the bridge method for a procedure path.
 *
 * The default tries the dotted path first and falls back to the last segment,
 * so a flat router (`["get_message"]`) and a nested one (`["posts", "list"]`,
 * `["users", "list"]`) both work without configuration.
 */
export function resolveMethodName(
  path: string[],
  api: BridgeApi,
  resolver?: MethodResolver,
): string {
  if (resolver) return resolver(path, api);
  const dotted = path.join(".");
  if (path.length > 1 && typeof api[dotted] === "function") return dotted;
  return path[path.length - 1] ?? "";
}

/** True when a procedure result is the namespaced subscription descriptor. */
export function isSubscriptionDescriptor(
  value: unknown,
  shape: DescriptorShape = {},
): boolean {
  if (value === null || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  const key = shape.subKey ?? DEFAULT_LINK_OPTIONS.subKey;
  const kind = shape.subValue ?? DEFAULT_LINK_OPTIONS.subValue;
  return record[key] === kind && typeof record.id === "string";
}

/** Reads the subscription id out of a descriptor. */
export function subscriptionId(value: unknown): string {
  return (value as Record<string, unknown>).id as string;
}

/** Marker of the protocol's first version. Removed: it is rejected, never accepted. */
const REMOVED_SUB_KEY = "__sub__";

/**
 * Rejects a result that reaches for the subscription namespace without using
 * the one accepted shape.
 *
 * Call it after `isSubscriptionDescriptor` returned false, before handing the
 * result back as an ordinary value. A procedure that returns the removed
 * `{"__sub__": "<id>"}` marker, a `$orpc` value other than `"subscription"`, or
 * a descriptor without a string `id` is a bug in the bridge, not a value: it
 * fails here with a message that names the expected shape, instead of surfacing
 * later as a stream that never starts or a payload nobody expected.
 */
export function rejectMalformedDescriptor(
  value: unknown,
  shape: DescriptorShape = {},
): void {
  if (isSubscriptionDescriptor(value, shape)) return;
  if (value === null || typeof value !== "object") return;
  const record = value as Record<string, unknown>;
  const key = shape.subKey ?? DEFAULT_LINK_OPTIONS.subKey;
  const kind = shape.subValue ?? DEFAULT_LINK_OPTIONS.subValue;

  if (typeof record[REMOVED_SUB_KEY] === "string") {
    throw new BridgeProtocolError(
      `procedure returned the removed legacy descriptor {"__sub__": "<id>"}; ` +
        `return {"${key}": "${kind}", "id": "<id>"} instead.`,
    );
  }
  if (record[key] === kind) {
    throw new BridgeProtocolError(
      `procedure returned {"${key}": "${kind}"} without a string "id", ` +
        `so it cannot be used as a subscription descriptor.`,
    );
  }
  if (key in record) {
    throw new BridgeProtocolError(
      `procedure returned "${key}": ${JSON.stringify(record[key])}; ` +
        `the only accepted subscription marker is "${kind}".`,
    );
  }
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * Waits for `getApi()` to return an API object, retrying per `retry`.
 * Throws `BridgeNotReadyError` when the API never shows up.
 */
export async function resolveApi(
  getApi: () => BridgeApi | undefined,
  retry: RetryPolicy | false = false,
): Promise<BridgeApi> {
  const attempts = retry === false ? 0 : Math.max(0, retry.attempts ?? 2);
  const delayMs = retry === false ? 0 : Math.max(0, retry.delayMs ?? 100);
  for (let attempt = 0; ; attempt += 1) {
    const api = getApi();
    if (api) return api;
    if (attempt >= attempts) throw new BridgeNotReadyError();
    await delay(delayMs);
  }
}

export interface CallOptions {
  /** Reject after this many ms; 0 waits forever. */
  timeoutMs?: number;
  /** Aborts the pending call (pywebview cannot cancel Python; the promise just rejects). */
  signal?: AbortSignal;
}

/**
 * Invokes one bridge method.
 *
 * `undefined` means "this procedure takes no input" and the argument is left
 * out entirely. `null` is a value the caller chose to send, so it is passed
 * through — a procedure whose input is legitimately `null` must receive it.
 */
export async function callMethod(
  api: BridgeApi,
  method: string,
  input: unknown,
  options: CallOptions = {},
): Promise<unknown> {
  if (!method || typeof api[method] !== "function") {
    throw new BridgeMethodError(`pywebview.api has no method "${String(method)}".`);
  }
  const invoke = async (): Promise<unknown> =>
    input === undefined ? await api[method]() : await api[method](input);

  const { timeoutMs = 0, signal } = options;
  if (signal?.aborted) throw new BridgeTimeoutError("call aborted before it started");
  if (timeoutMs <= 0 && !signal) return invoke();

  let timer: ReturnType<typeof setTimeout> | undefined;
  let onAbort: (() => void) | undefined;
  try {
    const guards: Promise<never>[] = [];
    if (timeoutMs > 0) {
      guards.push(
        new Promise<never>((_, reject) => {
          timer = setTimeout(
            () =>
              reject(
                new BridgeTimeoutError(
                  `pywebview.api.${method} did not answer within ${timeoutMs} ms.`,
                ),
              ),
            timeoutMs,
          );
        }),
      );
    }
    if (signal) {
      guards.push(
        new Promise<never>((_, reject) => {
          onAbort = () => reject(new BridgeTimeoutError(`pywebview.api.${method} was aborted.`));
          signal.addEventListener("abort", onAbort, { once: true });
        }),
      );
    }
    return await Promise.race([invoke(), ...guards]);
  } finally {
    if (timer !== undefined) clearTimeout(timer);
    if (signal && onAbort) signal.removeEventListener("abort", onAbort);
  }
}

export interface FrameSource {
  /** Next frame as an iterator result; never resolves twice concurrently. */
  next(): Promise<IteratorResult<unknown, unknown>>;
  /** Stops the stream and tells Python to stop producing. Idempotent. */
  close(): Promise<void>;
}

export interface SubscriptionOptions {
  id: string;
  api: BridgeApi;
  subscribeState: SubscribeState;
  frameStateKey?: string;
  readyMethod?: string | null;
  cancelMethod?: string | null;
  streamReadyTimeoutMs?: number;
  maxBufferedFrames?: number;
  onFrameGap?: (gap: FrameGap) => void;
  signal?: AbortSignal;
}

/**
 * Turns one subscription id into a pull-based frame source.
 *
 * Guarantees the link relies on: frames for other subscriptions are ignored,
 * the state listener and the abort listener are released on close, an already
 * aborted signal closes the stream immediately, a missing or refused readiness
 * acknowledgement ends the stream with an error instead of hanging, a slow
 * consumer gets a bounded buffer rather than unbounded memory, and a gap in the
 * sequence numbers is reported instead of silently losing a frame.
 */
export function createFrameSource(options: SubscriptionOptions): FrameSource {
  const {
    id,
    api,
    subscribeState,
    frameStateKey = DEFAULT_LINK_OPTIONS.frameStateKey,
    readyMethod = DEFAULT_LINK_OPTIONS.readyMethod,
    cancelMethod = DEFAULT_LINK_OPTIONS.cancelMethod,
    streamReadyTimeoutMs = DEFAULT_LINK_OPTIONS.streamReadyTimeoutMs,
    maxBufferedFrames = DEFAULT_LINK_OPTIONS.maxBufferedFrames,
    onFrameGap,
    signal,
  } = options;

  const queue: Array<IteratorResult<unknown, unknown>> = [];
  const errors: unknown[] = [];
  let closed = false;
  let confirmed = false;
  let lastSeq: number | undefined;
  let notify: (() => void) | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;

  const wake = (): void => {
    notify?.();
    notify = null;
  };

  const finish = (): void => {
    if (closed) return;
    closed = true;
    if (timer !== undefined) {
      clearTimeout(timer);
      timer = undefined;
    }
    unsubscribe();
    if (signal && onAbort) signal.removeEventListener("abort", onAbort);
    wake();
  };

  const fail = (error: unknown): void => {
    if (closed) return;
    errors.push(error);
    finish();
  };

  const confirm = (): void => {
    if (confirmed) return;
    confirmed = true;
    if (timer !== undefined) {
      clearTimeout(timer);
      timer = undefined;
    }
  };

  const checkSequence = (seq: number | undefined): void => {
    if (typeof seq !== "number") return;
    if (lastSeq !== undefined && seq !== lastSeq + 1) {
      const gap: FrameGap = { streamId: id, expected: lastSeq + 1, received: seq };
      if (onFrameGap) onFrameGap(gap);
      else {
        console.warn(
          `[orpc] stream ${id} skipped frames: expected ${gap.expected}, received ${gap.received}`,
        );
      }
    }
    lastSeq = seq;
  };

  const unsubscribe = subscribeState(frameStateKey, (value) => {
    if (closed) return;
    const envelope = value as FrameEnvelope | null;
    if (!envelope || envelope.id !== id || !envelope.frame) return;
    const frame = envelope.frame;
    checkSequence(envelope.seq);

    switch (frame.event) {
      case "message":
        if (queue.length >= maxBufferedFrames) {
          fail(
            new Error(
              `stream ${id} buffered ${maxBufferedFrames} frames without being consumed.`,
            ),
          );
          return;
        }
        confirm();
        queue.push({ done: false, value: frame.data });
        wake();
        break;
      case "error":
        confirm();
        errors.push(new Error(frame.data));
        finish();
        break;
      case "close":
        confirm();
        queue.push({ done: true, value: undefined });
        finish();
        break;
    }
  });

  const onAbort = (): void => {
    void close();
  };

  // Readiness handshake: Python holds its frames until the consumer's handler
  // is installed, so this call is what starts the stream. A bridge without the
  // method, or one that answers `{ready: false}`, must end the stream loudly:
  // staying quiet would leave `next()` pending forever.
  if (readyMethod) {
    const ready = api[readyMethod];
    if (typeof ready !== "function") {
      fail(
        new Error(
          `bridge method "${readyMethod}" is missing, so stream ${id} can never start.`,
        ),
      );
    } else {
      void Promise.resolve(ready.call(api, id))
        .then((ack) => {
          if (closed) return;
          const answer = ack as { ready?: boolean; reason?: string } | undefined;
          if (answer && answer.ready === false) {
            fail(
              new Error(
                `stream ${id} was refused by the bridge (${answer.reason ?? "not ready"}).`,
              ),
            );
            return;
          }
          confirm();
        })
        .catch((error: unknown) => {
          fail(error instanceof Error ? error : new Error(String(error)));
        });
    }
  }

  if (streamReadyTimeoutMs > 0 && !closed) {
    timer = setTimeout(() => {
      if (confirmed || closed) return;
      fail(
        new BridgeTimeoutError(
          `stream ${id} did not start within ${streamReadyTimeoutMs} ms ` +
            `(no readiness acknowledgement and no frame).`,
        ),
      );
    }, streamReadyTimeoutMs);
  }

  if (signal?.aborted) {
    // The consumer is already gone: a listener registered now would never fire,
    // and Python would keep producing into a stream nobody reads.
    void close();
  } else {
    signal?.addEventListener("abort", onAbort, { once: true });
  }

  async function close(): Promise<void> {
    if (closed) return;
    finish();
    if (!cancelMethod) return;
    const cancel = api[cancelMethod];
    if (typeof cancel !== "function") return;
    try {
      await cancel.call(api, id);
    } catch {
      // best-effort: Python drops the subscription when the window goes away
    }
  }

  return {
    async next(): Promise<IteratorResult<unknown, unknown>> {
      while (queue.length === 0 && errors.length === 0 && !closed) {
        await new Promise<void>((resolve) => {
          notify = resolve;
        });
      }
      // Buffered data first: a stream that yielded values before it failed must
      // deliver them, then throw. Reporting the error first would drop them.
      const item = queue.shift();
      if (item) return item;
      if (errors.length > 0) {
        const error = errors.shift();
        closed = true;
        throw error;
      }
      return { done: true, value: undefined };
    },
    close,
  };
}
