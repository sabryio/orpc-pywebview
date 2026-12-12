/**
 * Tests for the generic state layer: one shared "change" listener, per-key
 * routing, idempotent unsubscribing, and the readiness signal the link uses to
 * hold its stream handshake.
 *
 * The module reads `window` lazily, so the fake page is installed before the
 * module is imported — and the "pywebview is not up yet" cases come first,
 * because wiring the channel is a one-way transition for the page.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { getEventListeners } from "node:events";

/** The fake page: a window-level EventTarget with pywebview attached later. */
const page = new EventTarget() as EventTarget & { pywebview?: unknown };
globalThis.window = page as unknown as Window & typeof globalThis;

const { onStateChange, readState, stateChannelReady } = await import(
  "../src/pywebview-state.ts"
);

/** The pywebview state proxy: an EventTarget that also holds the values. */
function createState(): EventTarget & Record<string, unknown> {
  return new EventTarget() as EventTarget & Record<string, unknown>;
}

function change(state: EventTarget & Record<string, unknown>, key: string, value: unknown): void {
  state[key] = value;
  state.dispatchEvent(new CustomEvent("change", { detail: { key, value } }));
}

const state = createState();

test("reads no state and promises nothing before pywebview injects it", () => {
  assert.equal(readState("server_time"), undefined);

  // Five callers waiting for the channel must not leave five window listeners.
  for (let index = 0; index < 5; index += 1) {
    onStateChange(`key_${index}`, () => {});
  }
  void stateChannelReady();
  assert.equal(getEventListeners(page, "pywebviewready").length, 1);
});

test("stateChannelReady resolves once pywebview injects the channel", async () => {
  page.pywebview = { state };
  page.dispatchEvent(new Event("pywebviewready"));

  await Promise.race([
    stateChannelReady(),
    new Promise((_, reject) => setTimeout(() => reject(new Error("never became ready")), 50)),
  ]);
  assert.equal(getEventListeners(page, "pywebviewready").length, 0);
});

test("delivers a change to the listeners of that key only", () => {
  const seen: unknown[] = [];
  const other: unknown[] = [];
  const off = onStateChange("server_time", (value) => seen.push(value));
  const offOther = onStateChange("counter", (value) => other.push(value));

  change(state, "server_time", "12:00:00 UTC");
  change(state, "counter", 7);

  assert.deepEqual(seen, ["12:00:00 UTC"]);
  assert.deepEqual(other, [7]);
  off();
  offOther();
});

test("unsubscribing twice is safe and stops delivery", () => {
  const seen: unknown[] = [];
  const off = onStateChange("twice", (value) => seen.push(value));
  change(state, "twice", 1);
  off();
  off();
  change(state, "twice", 2);
  assert.deepEqual(seen, [1]);
});

test("a throwing listener does not stop the others", () => {
  const seen: unknown[] = [];
  const offBad = onStateChange("mixed", () => {
    throw new Error("listener exploded");
  });
  const offGood = onStateChange("mixed", (value) => seen.push(value));

  change(state, "mixed", "still delivered");

  assert.deepEqual(seen, ["still delivered"]);
  offBad();
  offGood();
});

test("readState returns the value the page currently holds", () => {
  change(state, "server_time", "12:00:01 UTC");
  assert.equal(readState("server_time"), "12:00:01 UTC");
  assert.equal(readState("never_set"), undefined);
});
