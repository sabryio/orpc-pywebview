import test from "node:test";
import assert from "node:assert/strict";
import { getEventListeners } from "node:events";

import type { ClientContext, ClientOptions } from "@orpc/client";

import {
  BridgeMethodError,
  BridgeNotReadyError,
  BridgeProtocolError,
  BridgeTimeoutError,
  callMethod,
  createFrameSource,
  isSubscriptionDescriptor,
  rejectMalformedDescriptor,
  resolveApi,
  resolveMethodName,
  subscriptionId,
} from "../src/rpc/pywebview-core.ts";
import type { BridgeApi, SubscribeState } from "../src/rpc/pywebview-core.ts";
import { PywebviewLink } from "../src/rpc/link.ts";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const FRAME_KEY = "orpc_frame";

/** Stand-in for pywebview's shared state: one listener set per key. */
function createStateBus() {
  const listeners = new Map<string, Set<(value: unknown) => void>>();
  const subscribe: SubscribeState = (key, listener) => {
    let set = listeners.get(key);
    if (!set) {
      set = new Set();
      listeners.set(key, set);
    }
    set.add(listener);
    return () => {
      const current = listeners.get(key);
      if (!current) return;
      current.delete(listener);
      if (current.size === 0) listeners.delete(key);
    };
  };
  const emit = (key: string, value: unknown): void => {
    for (const listener of [...(listeners.get(key) ?? [])]) listener(value);
  };
  const count = (key: string): number => listeners.get(key)?.size ?? 0;
  return { subscribe, emit, count };
}

/** Builds an API object whose methods record their calls. */
function createApi(handlers: Record<string, (arg?: unknown) => unknown>) {
  const calls: Array<{ method: string; args: unknown[] }> = [];
  const api: BridgeApi = {};
  for (const [name, handler] of Object.entries(handlers)) {
    api[name] = async (...args: unknown[]) => {
      calls.push({ method: name, args });
      return handler(args[0]);
    };
  }
  return { api, calls };
}

const tick = (ms = 5): Promise<void> => new Promise((resolve) => setTimeout(resolve, ms));

function frame(state: ReturnType<typeof createStateBus>, id: string, frame: unknown, seq = 1): void {
  state.emit(FRAME_KEY, { id, seq, frame });
}

// ---------------------------------------------------------------------------
// Method resolution
// ---------------------------------------------------------------------------

test("resolves a flat procedure path by its last segment", () => {
  const { api } = createApi({ get_message: () => "hi" });
  assert.equal(resolveMethodName(["get_message"], api), "get_message");
});

test("resolves a nested path to its dotted bridge method", () => {
  const { api } = createApi({ "posts.list": () => [], "users.list": () => [] });
  assert.equal(resolveMethodName(["posts", "list"], api), "posts.list");
  assert.equal(resolveMethodName(["users", "list"], api), "users.list");
});

test("falls back to the last segment when no dotted method exists", () => {
  const { api } = createApi({ list: () => [] });
  assert.equal(resolveMethodName(["posts", "list"], api), "list");
});

test("honours a custom resolver", () => {
  const { api } = createApi({ rpc_posts_list: () => [] });
  const resolver = (path: string[]): string => `rpc_${path.join("_")}`;
  assert.equal(resolveMethodName(["posts", "list"], api, resolver), "rpc_posts_list");
});

// ---------------------------------------------------------------------------
// Regular calls
// ---------------------------------------------------------------------------

test("passes the input to the bridge method", async () => {
  const { api, calls } = createApi({ analyze: () => ({ ok: true }) });
  const result = await callMethod(api, "analyze", { text: "hi" });
  assert.deepEqual(result, { ok: true });
  assert.deepEqual(calls, [{ method: "analyze", args: [{ text: "hi" }] }]);
});

test("omits the argument entirely for zero-input procedures", async () => {
  const { api, calls } = createApi({ ping: () => "pong" });
  await callMethod(api, "ping", undefined);
  assert.deepEqual(calls, [{ method: "ping", args: [] }]);
});

test("rejects an unknown bridge method with a clear error", async () => {
  const { api } = createApi({ ping: () => "pong" });
  await assert.rejects(() => callMethod(api, "nope", null), BridgeMethodError);
});

test("rejects a call that outlives its timeout", async () => {
  const api: BridgeApi = { slow: () => new Promise(() => {}) };
  await assert.rejects(() => callMethod(api, "slow", null, { timeoutMs: 20 }), BridgeTimeoutError);
});

test("rejects a pending call when its signal aborts", async () => {
  const api: BridgeApi = { slow: () => new Promise(() => {}) };
  const controller = new AbortController();
  const pending = callMethod(api, "slow", null, { signal: controller.signal });
  controller.abort();
  await assert.rejects(() => pending, BridgeTimeoutError);
});

test("retries while pywebview has not injected the API yet", async () => {
  let attempts = 0;
  const { api } = createApi({ ping: () => "pong" });
  const getApi = (): BridgeApi | undefined => {
    attempts += 1;
    return attempts > 2 ? api : undefined;
  };
  const resolved = await resolveApi(getApi, { attempts: 5, delayMs: 1 });
  assert.equal(resolved, api);
  assert.equal(attempts, 3);
});

test("gives up with BridgeNotReadyError when the API never appears", async () => {
  await assert.rejects(() => resolveApi(() => undefined, { attempts: 1, delayMs: 1 }), BridgeNotReadyError);
  await assert.rejects(() => resolveApi(() => undefined, false), BridgeNotReadyError);
});

// ---------------------------------------------------------------------------
// Subscription descriptors
// ---------------------------------------------------------------------------

test("recognises a namespaced subscription descriptor and reads its id", () => {
  const descriptor = { $orpc: "subscription", id: "abc" };
  assert.equal(isSubscriptionDescriptor(descriptor), true);
  assert.equal(subscriptionId(descriptor), "abc");
  assert.equal(isSubscriptionDescriptor({ $orpc: "subscription" }), false);
  assert.equal(isSubscriptionDescriptor({ $orpc: "other", id: "abc" }), false);
  assert.equal(isSubscriptionDescriptor(null), false);
  assert.equal(isSubscriptionDescriptor("abc"), false);
});

test("does not mistake ordinary payloads for a stream", () => {
  // A procedure whose own data happens to look like a marker.
  assert.equal(isSubscriptionDescriptor({ id: "abc" }), false);
  assert.equal(isSubscriptionDescriptor({ $orpc: "subscription", id: 1 }), false);
  assert.equal(isSubscriptionDescriptor({ subscription: "abc" }), false);
});

test("rejects the removed legacy __sub__ marker with a clear error", () => {
  // The marker of the first protocol version is gone: it is never accepted.
  assert.equal(isSubscriptionDescriptor({ __sub__: "abc" }), false);
  assert.throws(
    () => rejectMalformedDescriptor({ __sub__: "abc" }),
    (error: unknown) => {
      assert.ok(error instanceof BridgeProtocolError);
      assert.match((error as Error).message, /removed legacy descriptor/);
      assert.match((error as Error).message, /"\$orpc": "subscription"/);
      return true;
    },
  );
});

test("rejects every other shape that reaches for the subscription namespace", () => {
  assert.throws(
    () => rejectMalformedDescriptor({ $orpc: "subscription" }),
    BridgeProtocolError,
  );
  assert.throws(
    () => rejectMalformedDescriptor({ $orpc: "subscription", id: 1 }),
    BridgeProtocolError,
  );
  assert.throws(
    () => rejectMalformedDescriptor({ $orpc: "other", id: "abc" }),
    BridgeProtocolError,
  );
  // Ordinary results and the accepted descriptor pass straight through.
  assert.doesNotThrow(() => rejectMalformedDescriptor({ message: "hi", count: 1 }));
  assert.doesNotThrow(() => rejectMalformedDescriptor({ $orpc: "subscription", id: "abc" }));
  assert.doesNotThrow(() => rejectMalformedDescriptor("plain value"));
  assert.doesNotThrow(() => rejectMalformedDescriptor(null));
});

test("recognises a custom descriptor shape", () => {
  const shape = { subKey: "$stream", subValue: "yes" };
  assert.equal(isSubscriptionDescriptor({ $stream: "yes", id: "abc" }, shape), true);
  assert.equal(isSubscriptionDescriptor({ $orpc: "subscription", id: "abc" }, shape), false);
  assert.equal(isSubscriptionDescriptor({ __sub__: "abc" }, shape), false);
  assert.throws(
    () => rejectMalformedDescriptor({ __sub__: "abc" }, shape),
    BridgeProtocolError,
  );
});

test("PywebviewLink fails loudly on a legacy descriptor and passes a value through", async () => {
  const { api } = createApi({
    ping: () => "pong",
    legacy_stream: () => ({ __sub__: "abc" }),
  });
  const link = new PywebviewLink({ getApi: () => api, retry: false });
  const options = {} as ClientOptions<ClientContext>;

  assert.equal(await link.call(["ping"], undefined, options), "pong");
  await assert.rejects(
    () => link.call(["legacy_stream"], undefined, options),
    (error: unknown) => {
      assert.ok(error instanceof BridgeProtocolError);
      assert.match((error as Error).message, /__sub__/);
      return true;
    },
  );
});

test("passes a null input through instead of dropping it", async () => {
  const { api, calls } = createApi({ echo: (arg) => arg });
  await callMethod(api, "echo", null);
  await callMethod(api, "echo", undefined);
  assert.deepEqual(calls, [
    { method: "echo", args: [null] },
    { method: "echo", args: [] },
  ]);
});

// ---------------------------------------------------------------------------
// Streams
// ---------------------------------------------------------------------------

test("delivers message frames then completes on close", async () => {
  const state = createStateBus();
  const { api } = createApi({ sub_ready: () => ({ ready: true }) });
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
  });

  frame(state, "s1", { event: "message", data: 1 });
  frame(state, "s1", { event: "message", data: 2 });
  frame(state, "s1", { event: "close" });

  assert.deepEqual(await source.next(), { done: false, value: 1 });
  assert.deepEqual(await source.next(), { done: false, value: 2 });
  assert.deepEqual(await source.next(), { done: true, value: undefined });
});

test("delivers identical consecutive payloads twice", async () => {
  const state = createStateBus();
  const { api } = createApi({ sub_ready: () => ({ ready: true }) });
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
  });

  frame(state, "s1", { event: "message", data: 5 }, 1);
  frame(state, "s1", { event: "message", data: 5 }, 2);

  assert.deepEqual(await source.next(), { done: false, value: 5 });
  assert.deepEqual(await source.next(), { done: false, value: 5 });
});

test("ignores frames addressed to another subscription", async () => {
  const state = createStateBus();
  const { api } = createApi({ sub_ready: () => ({ ready: true }) });
  const source = createFrameSource({
    id: "mine",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
  });

  frame(state, "other", { event: "message", data: "not mine" });
  frame(state, "mine", { event: "message", data: "mine" });

  assert.deepEqual(await source.next(), { done: false, value: "mine" });
});

test("delivers the frames that arrived before an error, then throws", async () => {
  const state = createStateBus();
  const { api } = createApi({ sub_ready: () => ({ ready: true }) });
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
  });

  frame(state, "s1", { event: "message", data: "first" }, 1);
  frame(state, "s1", { event: "error", data: "late failure" }, 2);

  assert.deepEqual(await source.next(), { done: false, value: "first" });
  await assert.rejects(() => source.next(), /late failure/);
});

test("throws the message carried by an error frame", async () => {
  const state = createStateBus();
  const { api } = createApi({ sub_ready: () => ({ ready: true }) });
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
  });

  frame(state, "s1", { event: "error", data: "boom" });

  await assert.rejects(() => source.next(), /boom/);
  assert.deepEqual(await source.next(), { done: true, value: undefined });
});

test("calls the readiness method with the subscription id", async () => {
  const state = createStateBus();
  const { api, calls } = createApi({ sub_ready: () => ({ ready: true }) });
  createFrameSource({ id: "s9", api, subscribeState: state.subscribe, streamReadyTimeoutMs: 0 });
  await tick();
  assert.deepEqual(calls, [{ method: "sub_ready", args: ["s9"] }]);
});

test("ends the stream when the bridge refuses the subscription", async () => {
  const state = createStateBus();
  const { api } = createApi({ sub_ready: () => ({ ready: false, reason: "unknown-subscription" }) });
  const source = createFrameSource({
    id: "stale",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
  });

  await assert.rejects(() => source.next(), /refused by the bridge/);
});

test("ends the stream when the readiness method is missing", async () => {
  const state = createStateBus();
  const { api } = createApi({});
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
  });

  await assert.rejects(() => source.next(), /is missing/);
});

test("reports a bridge error raised by the readiness call", async () => {
  const state = createStateBus();
  const { api } = createApi({
    sub_ready: () => {
      throw new Error("bridge exploded");
    },
  });
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
  });

  await assert.rejects(() => source.next(), /bridge exploded/);
});

test("works without a readiness handshake", async () => {
  const state = createStateBus();
  const { api, calls } = createApi({});
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    readyMethod: null,
    streamReadyTimeoutMs: 0,
  });

  frame(state, "s1", { event: "message", data: "go" });
  assert.deepEqual(await source.next(), { done: false, value: "go" });
  assert.deepEqual(calls, []);
});

test("rejects a stream that never starts instead of hanging", async () => {
  const state = createStateBus();
  // The readiness call never answers and no frame ever arrives.
  const api: BridgeApi = { sub_ready: () => new Promise(() => {}) };
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 20,
  });

  await assert.rejects(() => source.next(), /did not start within 20 ms/);
  assert.equal(state.count(FRAME_KEY), 0);
});

test("close() cancels the subscription and releases both listeners", async () => {
  const state = createStateBus();
  const { api, calls } = createApi({ sub_ready: () => ({ ready: true }), sub_cancel: () => ({}) });
  const controller = new AbortController();
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
    signal: controller.signal,
  });

  assert.equal(state.count(FRAME_KEY), 1);
  assert.equal(getEventListeners(controller.signal, "abort").length, 1);

  await source.close();

  assert.equal(state.count(FRAME_KEY), 0);
  assert.equal(getEventListeners(controller.signal, "abort").length, 0);
  assert.deepEqual(calls.at(-1), { method: "sub_cancel", args: ["s1"] });
  assert.deepEqual(await source.next(), { done: true, value: undefined });
});

test("aborting the signal closes the stream", async () => {
  const state = createStateBus();
  const { api, calls } = createApi({ sub_ready: () => ({ ready: true }), sub_cancel: () => ({}) });
  const controller = new AbortController();
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
    signal: controller.signal,
  });

  const pending = source.next();
  controller.abort();

  assert.deepEqual(await pending, { done: true, value: undefined });
  assert.equal(state.count(FRAME_KEY), 0);
  assert.equal(calls.at(-1)?.method, "sub_cancel");
});

test("a signal that is already aborted closes the stream at once", async () => {
  const state = createStateBus();
  const { api, calls } = createApi({ sub_ready: () => ({ ready: true }), sub_cancel: () => ({}) });
  const controller = new AbortController();
  controller.abort();
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
    signal: controller.signal,
  });

  assert.deepEqual(await source.next(), { done: true, value: undefined });
  assert.equal(state.count(FRAME_KEY), 0);
  assert.equal(calls.at(-1)?.method, "sub_cancel");
});

test("reports a gap in the sequence numbers instead of losing it", async () => {
  const state = createStateBus();
  const { api } = createApi({ sub_ready: () => ({ ready: true }) });
  const gaps: unknown[] = [];
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
    onFrameGap: (gap) => gaps.push(gap),
  });

  frame(state, "s1", { event: "message", data: "a" }, 1);
  frame(state, "s1", { event: "message", data: "c" }, 3);

  assert.deepEqual(await source.next(), { done: false, value: "a" });
  assert.deepEqual(await source.next(), { done: false, value: "c" });
  assert.deepEqual(gaps, [{ streamId: "s1", expected: 2, received: 3 }]);
});

test("close() is idempotent", async () => {
  const state = createStateBus();
  const { api, calls } = createApi({ sub_ready: () => ({ ready: true }), sub_cancel: () => ({}) });
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
  });

  await source.close();
  await source.close();

  assert.equal(calls.filter((call) => call.method === "sub_cancel").length, 1);
});

test("tolerates a bridge without a cancel method", async () => {
  const state = createStateBus();
  const { api } = createApi({ sub_ready: () => ({ ready: true }) });
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
  });
  await source.close();
  assert.equal(state.count(FRAME_KEY), 0);
});

test("errors instead of buffering without limit", async () => {
  const state = createStateBus();
  const { api } = createApi({ sub_ready: () => ({ ready: true }) });
  const source = createFrameSource({
    id: "s1",
    api,
    subscribeState: state.subscribe,
    streamReadyTimeoutMs: 0,
    maxBufferedFrames: 2,
  });

  for (let value = 0; value < 5; value += 1) {
    frame(state, "s1", { event: "message", data: value }, value + 1);
  }

  assert.deepEqual(await source.next(), { done: false, value: 0 });
  assert.deepEqual(await source.next(), { done: false, value: 1 });
  await assert.rejects(() => source.next(), /buffered 2 frames/);
});
