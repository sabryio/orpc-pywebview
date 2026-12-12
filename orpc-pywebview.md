# oRPC + pywebview: typed RPC with real-time streaming for desktop apps

A complete guide to wiring a Python backend to a React frontend inside a pywebview desktop app — no HTTP server, no WebSockets, full end-to-end type safety.

---

## Why this stack

pywebview embeds a system WebView and exposes a Python class as `window.pywebview.api`. Every method becomes an async JavaScript function that calls directly into Python. Combined with oRPC's contract-first approach, you get:

- **Type-safe procedures** — the TypeScript contract and Python pydantic schemas are aligned; a mismatch fails at build time or on first call.
- **Real-time streaming** — procedures that return an async iterator on the JS side, backed by pywebview 6's shared state channel instead of SSE or WebSockets.
- **No server** — zero HTTP infrastructure; works offline from a local file.

---

## Prerequisites

| Tool             | Minimum version | Notes                                                |
| ---------------- | --------------- | ---------------------------------------------------- |
| Python           | 3.12            | For `type` alias syntax; 3.11 works with `TypeAlias` |
| pywebview        | 6.0             | Shared state (`Window.state`) added in 6.0           |
| pydantic         | 2.9             | For input validation and camelCase serialisation     |
| Node.js / Bun    | any recent      | For the React build                                  |
| `@orpc/contract` | 2.0 beta        | Procedure builder + `asyncIteratorObject`            |
| `@orpc/client`   | 2.0 beta        | `createORPCClient`, `AsyncIteratorClass`             |
| `zod`            | 4.x             | Schema validation in the contract                    |

---

## Project layout

```
my-app/
├── src/my_app/
│   └── presentation/
│       ├── orpc_bridge/    ← copy the package once; never edit per-app
│       ├── schemas.py       ← app wire shapes (pydantic)
│       ├── bridge.py        ← app Bridge class (pywebview.api)
│       ├── event_push.py    ← domain → wire mapping
│       └── app.py           ← composition root
└── ui-src/
    └── src/
        ├── pywebview.d.ts   ← copy once; ambient window type
        ├── pywebview-state.ts ← copy once; generic state helpers
        └── rpc/
            ├── link.ts      ← copy once; PywebviewLink
            ├── contract.ts  ← app procedures (oRPC + Zod)
            └── index.ts     ← wires link + contract → orpc client
```

Files marked **copy once** have zero app-domain knowledge and do not need editing between projects.

---

## Part 1 — Python side

### 1.1 `orpc_bridge/` — the reusable protocol package

Copy this directory verbatim. It has no dependencies outside the standard library, and it exposes the
`Bridge` base class as well as the hub, so an app only writes its own procedures on top of it.

**What it provides:**

```python
push_state(window, key, value)
```

Assigns any value to a top-level key on `window.state`. pywebview JSON-serialises it and fires a `"change"` event on `pywebview.state` in JS. Thread-safe; failures are logged, never raised.

```python
class SubscriptionHub:
    def __init__(self, window=None)
    def attach(window)              # call after webview.create_window
    def open(topic: str) -> dict    # call from a streaming procedure
    def cancel(sub_id: str) -> dict # expose as Bridge.sub_cancel
    def topics() -> list[str]       # introspect active topics

    def publish(topic, data)        # push a yielded value
    def fail(topic, message)        # push an error + close
    def close(topic)                # normal completion
```

**Protocol constants:**

- `SUB_DESCRIPTOR = "$orpc"` + `SUB_DESCRIPTOR_KIND = "subscription"` — the namespaced marker in the
  descriptor dict returned by `open()` (`{"$orpc": "subscription", "id": "<uuid>"}`)
- `FRAME_STATE_KEY = "orpc_frame"` — state key carrying frame envelopes to JS

The hub is thread-safe and can be called from worker threads.

### 1.2 `schemas.py` — wire shapes (pydantic)

One file per app. Define every input your bridge accepts and every output it returns.

```python
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from typing import TypeVar

class Wire(BaseModel):
    """All wire models inherit this — camelCase aliases on the wire."""
    model_config = ConfigDict(populate_by_name=True)

TWire = TypeVar("TWire", bound=Wire)

def validate_or_value_error(model: type[TWire], payload) -> TWire:
    """Validates or raises a one-line ValueError (not a verbose ValidationError)."""
    try:
        return model.model_validate(payload or {})
    except ValidationError as e:
        parts = [
            f"{'.'.join(str(l) for l in item['loc'])}: {item['msg']}"
            for item in e.errors()
        ]
        raise ValueError("; ".join(parts)) from e
```

**Input models** — one per procedure that takes arguments:

```python
class GetItemInput(Wire):
    item_id: str = Field(alias="itemId")

class CreateItemInput(Wire):
    name: str
    tags: list[str] = []
```

**Output models** — one per procedure return type:

```python
class ItemOut(Wire):
    item_id: str = Field(alias="itemId")
    name: str
    created_at: str = Field(alias="createdAt")
```

Serialise with `model.model_dump(by_alias=True)` — this produces the camelCase keys the JS contract expects.

**Event models** — discriminated union for streaming procedures:

```python
from typing import Literal

class ProgressEvent(Wire):
    kind: Literal["progress"] = "progress"
    item_id: str = Field(alias="itemId")
    percent: float

class DoneEvent(Wire):
    kind: Literal["done"] = "done"
    item_id: str = Field(alias="itemId")

WatchItemEvent = ProgressEvent | DoneEvent
```

### 1.3 `bridge.py` — the exposed API class

```python
import webview
from orpc_bridge import Bridge as OrpcBridge, SubscriptionHub
from .schemas import (
    GetItemInput, CreateItemInput, ItemOut,
    WatchItemInput, validate_or_value_error,
)

class Bridge:
    def __init__(self, hub: SubscriptionHub, ...):
        self._hub = hub

    def attach_window(self, window):
        self._window = window

    # ── regular procedures ──────────────────────────────────────────────────

    def get_item(self, payload=None) -> dict:
        req = validate_or_value_error(GetItemInput, payload)
        item = self._service.get(req.item_id)         # your domain logic
        return ItemOut(item_id=item.id, name=item.name, ...).model_dump(by_alias=True)

    def create_item(self, payload=None) -> dict:
        req = validate_or_value_error(CreateItemInput, payload)
        item = self._service.create(req.name, req.tags)
        return ItemOut(...).model_dump(by_alias=True)

    # ── streaming procedure ─────────────────────────────────────────────────

    def watch_item(self, payload=None) -> dict:
        req = validate_or_value_error(WatchItemInput, payload)
        # open() returns {"$orpc": "subscription", "id": "<uuid>"} — the link sees this and
        # converts the call into an AsyncIterator on the JS side
        return self._hub.open(topic=req.item_id)

    # ── cancellation (must be a public, non-underscore name) ───────────────

    def sub_cancel(self, sub_id: str) -> dict:
        return self._hub.cancel(sub_id)
```

> **Important:** pywebview does not expose methods whose names start with an underscore. `sub_cancel` and `sub_ready`, never `__sub_cancel__` / `__sub_ready__`.

### 1.4 Publishing frames from worker threads

Anywhere in your domain code — from a background thread, task, or callback — call the hub:

```python
# Blocks until the JS subscriber confirmed readiness (max ~10 s),
# then yields values. Returns False if cancelled or never confirmed —
# in that case publish nothing and stop.
if not hub.wait_ready(topic):
    return

hub.publish(item_id, {"kind": "progress", "itemId": item_id, "percent": 42.0})

# normal completion
hub.close(item_id)

# stream error
hub.fail(item_id, "Something went wrong")
```

For non-subscription pushes (e.g. push-only state like notifications), use `push_state`:

```python
from orpc_bridge import push_state

push_state(window, "notification", {"text": "Build finished", "level": "ok"})
```

### 1.5 `app.py` — composition root

```python
import webview
from .bridge import Bridge
from .event_push import EventSink     # your app's domain → wire mapping
from orpc_bridge import SubscriptionHub

def build() -> tuple[Bridge, SubscriptionHub]:
    hub = SubscriptionHub()
    sink = EventSink(hub)             # sink uses hub.publish/close/fail
    bridge = Bridge(hub=hub, sink=sink, ...)
    return bridge, hub

def main():
    bridge, hub = build()
    window = webview.create_window(
        title="My App",
        url="./ui/index.html",
        js_api=bridge,
        ...
    )
    bridge.attach_window(window)
    hub.attach(window)                # <— hub must be attached after window is created
    webview.start()
```

---

## Part 2 — TypeScript / React side

### 2.1 Ambient type declaration (`pywebview.d.ts`)

Copy this file once. It declares `window.pywebview` globally so every module in the project can access it without casting.

```typescript
declare global {
  interface Window {
    pywebview?: {
      api: {
        [method: string]: (...args: unknown[]) => Promise<unknown>;
      };
      state?: EventTarget & Record<string, unknown>;
      platform?: string;
      token?: string;
    };
  }
}
export {};
```

### 2.2 Generic state module (`pywebview-state.ts`)

Copy this file once. It wraps pywebview's state proxy into two clean primitives.

pywebview.state is a Proxy over an EventTarget. When Python assigns `window.state.key = value`, the value is JSON-decoded and a `"change"` CustomEvent fires on the proxy with `detail = { key, value }`.

```typescript
// Subscribe to one state key. Returns an unsubscribe function.
export function onStateChange(
  key: string,
  listener: (value: unknown) => void,
): () => void;

// Read the current value (useful for state that may have been set before subscribe).
export function readState(key: string): unknown;
```

The shared `"change"` listener on `pywebview.state` is wired lazily on first use and retried on `"pywebviewready"` if pywebview is not ready yet.

### 2.3 `rpc/link.ts` — the transport (`PywebviewLink`)

Copy this file once. It implements `ClientLink<ClientContext>` from `@orpc/client` and handles both regular and streaming calls.

**How it works:**

1. **Regular call:** `await api[methodName](input)` — returns the result.
2. **Streaming call:** if the result is `{ "$orpc": "subscription", "id": "<id>" }` (the older `{ "__sub__": "<id>" }` marker is still accepted), the link calls `createFrameSource(id, ...)` (in `rpc/pywebview-core.ts`) and wraps it in an `AsyncIteratorClass`.
3. **Frame routing:** `onStateChange("orpc_frame", ...)` listens for envelopes `{ id, seq, frame }` pushed by Python's hub and routes each frame to the iterator that owns the id.
4. **Cancellation:** when the iterator's `return()` or `AbortSignal` fires, the link calls `api.sub_cancel(id)` to tell Python to stop producing frames.

```typescript
import { PywebviewLink } from "./rpc/link";
import { createORPCClient } from "@orpc/client";

// Every bridge method name, the state key, the subscription marker and the
// timeouts are options — nothing is hard-coded in the transport.
const link = new PywebviewLink({
  readyMethod: "sub_ready",
  cancelMethod: "sub_cancel",
  frameStateKey: "orpc_frame",
  callTimeoutMs: 0,          // 0 = wait forever
  streamReadyTimeoutMs: 15_000,
});
const client = createORPCClient(link);
```

### 2.4 `rpc/contract.ts` — procedure definitions

One file per app. Define every procedure using oRPC's `oc` builder and Zod.

```typescript
import { asyncIteratorObject, oc } from "@orpc/contract";
import { z } from "zod";

// ── shared schemas ────────────────────────────────────────────────────────────

const ItemOut = z.object({
  itemId: z.string(),
  name: z.string(),
  createdAt: z.string(),
});

const Cancelled = z.object({ cancelled: z.literal(true) });

// ── event schemas (one per discriminated union member) ────────────────────────

const WatchEvent = z.discriminatedUnion("kind", [
  z.object({
    kind: z.literal("progress"),
    itemId: z.string(),
    percent: z.number(),
  }),
  z.object({ kind: z.literal("done"), itemId: z.string() }),
]);

// ── procedures ────────────────────────────────────────────────────────────────

const get_item = oc
  .input(z.object({ itemId: z.string() }))
  .output(z.union([ItemOut, Cancelled]));

const create_item = oc
  .input(z.object({ name: z.string(), tags: z.array(z.string()).optional() }))
  .output(ItemOut);

/**
 * Streaming procedure — Python returns { "$orpc": "subscription", id }, the link
 * converts it to an AsyncIterator<WatchEvent>.
 */
const watch_item = oc
  .input(z.object({ itemId: z.string() }))
  .output(asyncIteratorObject(WatchEvent));

export const contract = { get_item, create_item, watch_item };
```

> **Naming:** procedure names in the contract must exactly match the Python method names on the Bridge class (snake_case).

### 2.5 `rpc/index.ts` — the wired client

```typescript
import { createORPCClient } from "@orpc/client";
import type { RouterContractClient } from "@orpc/contract";
import { contract } from "./contract";
import { PywebviewLink } from "./link";

export { contract } from "./contract";

export const orpc: RouterContractClient<typeof contract> = createORPCClient(
  new PywebviewLink(),
);
```

### 2.6 Using the client in React

**Regular call:**

```typescript
import { orpc } from "./rpc";

const item = await orpc.get_item({ itemId: "abc" });
if (!("cancelled" in item)) {
  console.log(item.name);
}
```

**Streaming call:**

```typescript
const result = await orpc.create_item({ name: "New item" });
// result.itemId is the topic Python tracks

const stream = await orpc.watch_item({ itemId: result.itemId });
// stream is an AsyncIterator<WatchEvent>

for await (const event of stream) {
  if (event.kind === "progress") setPercent(event.percent);
  if (event.kind === "done") setDone(true);
}
```

**With cancellation (React useEffect):**

```typescript
useEffect(() => {
  const abort = new AbortController();

  async function run() {
    try {
      const stream = await orpc.watch_item(
        { itemId },
        { signal: abort.signal },
      );
      for await (const event of stream) {
        if (abort.signal.aborted) break;
        dispatch(event);
      }
    } catch (e) {
      if (!abort.signal.aborted) setError(String(e));
    }
  }

  void run();
  return () => abort.abort(); // cleans up on unmount; calls api.sub_cancel
}, [itemId]);
```

**Subscribing to non-RPC state pushes (e.g. notifications):**

```typescript
import { onStateChange, readState } from "./pywebview-state";

useEffect(() => {
  const unsubscribe = onStateChange("notification", (value) => {
    const n = value as { text: string; level: string };
    showToast(n.text, n.level);
  });
  // Drain any value set before the component mounted
  const existing = readState("notification");
  if (existing) showToast(...);

  return unsubscribe;
}, []);
```

---

## Part 3 — Full protocol reference

### Regular procedure flow

```
JS: orpc.get_item({ itemId: "abc" })
  → PywebviewLink.call(["get_item"], { itemId: "abc" }, options)
  → api["get_item"]({ itemId: "abc" })          ← pywebview Promise
  → Bridge.get_item({"itemId": "abc"})           ← Python thread
  → validate_or_value_error(GetItemInput, payload)
  → ItemOut(...).model_dump(by_alias=True)
  → {"itemId": "...", "name": "...", "createdAt": "..."}
JS receives plain object; oRPC validates it against the output Zod schema.
```

### Streaming procedure flow

```
JS: orpc.watch_item({ itemId: "abc" })
  → PywebviewLink.call(["watch_item"], { itemId: "abc" }, options)
  → api["watch_item"]({ itemId: "abc" })
  → Bridge.watch_item({"itemId": "abc"})
  → hub.open(topic="abc")
  → {"$orpc": "subscription", "id": "uuid-1234"}

Link detects {"$orpc": "subscription", "id": "uuid-1234"}
  → createFrameSource("uuid-1234", ...)
  → subscribes onStateChange("orpc_frame", ...)
  → calls api["sub_ready"]("uuid-1234")            ← handshake: handler is live
  → returns AsyncIteratorClass

Python worker thread:
  → hub.wait_ready("abc")                          ← blocks until sub_ready
  → hub.publish("abc", {"kind": "progress", "itemId": "abc", "percent": 42.0})
  → push_state(window, "orpc_frame", {"id": "uuid-1234", "seq": 1, "frame": {"event": "message", "data": {...}}})
  → window.state.orpc_frame = <dict>             ← pywebview propagates to JS
  → pywebview.state fires "change" event
  → onStateChange dispatcher routes to "uuid-1234" handler
  → queue.push({ done: false, value: {...} })
  → AsyncIteratorClass.next() resolves

Python worker thread (completion):
  → hub.close("abc")
  → push_state(window, "orpc_frame", {"id": "uuid-1234", "seq": 2, "frame": {"event": "close"}})
  → iterator queue.push({ done: true }) → for-await loop ends

JS cancellation:
  → abort.abort() or iterator.return()
  → cleanup() fires: unsubscribe(), api["sub_cancel"]("uuid-1234")
  → Bridge.sub_cancel("uuid-1234")
  → hub.cancel("uuid-1234")            ← removes from _subs; no more frames
```

### Frame envelope schema

Python writes to `window.state.orpc_frame` (a plain dict):

```python
{"id": "<sub_id>", "seq": <int>, "frame": <frame>}
```

Frame shapes, following oRPC's async-iterator contract (`message` = `yield`, `error` = `throw`,
`close` = `return`):

| `event`     | Additional keys       | Meaning                                  |
| ----------- | --------------------- | ---------------------------------------- |
| `"message"` | `"data": <any>`       | One yielded value                        |
| `"error"`   | `"data": "<message>"` | Stream failed; iterator throws           |
| `"close"`   | —                     | Normal completion; iterator returns done |

Ordering is part of the protocol: handshake, then data, then exactly one terminal frame (`close` after a
normal return, `error` after a raise — never both, never none, nothing after it). Cancellation is not a
terminal frame: `sub_cancel` means the consumer is gone, so Python stops producing and sends nothing.

`seq` is monotonic per subscription. It is not decoration: pywebview skips a state assignment whose value
equals the current one (`webview/state.py`), so two identical payloads in a row would otherwise collapse
into a single frame. The JS iterator drains buffered values before it throws, so a stream that fails
halfway still delivers what it produced.

### State key registry (by convention)

| Key          | Python writer                    | JS consumer              | Meaning                                            |
| ------------ | -------------------------------- | ------------------------ | -------------------------------------------------- |
| `orpc_frame` | `SubscriptionHub`                | `PywebviewLink`          | Subscription frame envelopes                       |
| Any app key  | `push_state(window, key, value)` | `onStateChange(key, cb)` | App-defined push (notifications, file drops, etc.) |

---

## Part 4 — Checklist for a new project

### Python

- [ ] Copy the `orpc_bridge` package into your project (no edits needed)
- [ ] Create `schemas.py` — `Wire` base, input models, output models, event union
- [ ] Create `Bridge` class with public methods for every procedure
- [ ] Every streaming procedure returns `hub.open(topic=...)`
- [ ] Workers call `hub.wait_ready(topic)` before their first `hub.publish(...)`
- [ ] Expose `sub_ready` (handshake) and `sub_cancel` (no leading underscores)
- [ ] In `app.py`: create `SubscriptionHub()`, call `hub.attach(window)` after `create_window`
- [ ] In `app.py`: pass `js_api=bridge` to `create_window`

### TypeScript / React

- [ ] Copy `pywebview.d.ts` into `src/`
- [ ] Copy `pywebview-state.ts` into `src/`
- [ ] Copy `rpc/link.ts` into `src/rpc/`
- [ ] Create `rpc/contract.ts` — one `oc.input(...).output(...)` per bridge method
- [ ] Use `asyncIteratorObject(EventSchema)` for streaming procedure outputs
- [ ] Create `rpc/index.ts` that exports `orpc: RouterContractClient<typeof contract>`
- [ ] Bootstrap: listen for `"pywebviewready"` before calling any procedure
- [ ] Streaming calls: use `AbortController` for cleanup on unmount

### Naming discipline

- Procedure names in the contract **must match** Python method names exactly (snake_case)
- Python output field names are snake_case; `model_dump(by_alias=True)` produces camelCase for JS
- Zod schemas use camelCase (what JS receives); pydantic models use snake_case internally

---

## Part 5 — Common mistakes

**`__sub_cancel__` not found on `pywebview.api`**
pywebview silently drops methods whose names start with an underscore. Name the method `sub_cancel`, not `__sub_cancel__`.

**Streaming iterator misses the first event(s)**
The worker published before the JS frame handler existed. The link calls `api.sub_ready(id)` right after installing its handler; Python workers must call `hub.wait_ready(topic)` before the first `hub.publish(...)`. Both ends must implement the handshake — older bridges without `sub_ready` still work, but rely on the worker's `wait_ready` timeout instead of the signal.

**Streaming iterator stalls**
Python must call `hub.close(topic)` or `hub.fail(topic, msg)` for the JS `for await` loop to end. If your domain emits a terminal event, make sure the event sink maps it to `hub.close()`.

**State set before the listener is wired**
State survives page reloads. If Python sets a key before the React component mounts, `onStateChange` will miss it. Use `readState(key)` once in `useEffect` to drain the initial value.

**`sub_cancel` called after the iterator already closed**
Harmless — the hub ignores `cancel` for unknown sub IDs.

**camelCase/snake_case mismatch**
pydantic `Field(alias="camelCase")` with `model_dump(by_alias=True)` on the Python side must match the Zod field name exactly. Add a test that calls `model_dump(by_alias=True)` on a fixture and asserts the expected keys.

**Multiple subscriptions on the same topic**
`hub.open(topic)` can be called multiple times with the same topic string — each call gets its own `sub_id`. All are notified when you call `hub.publish(topic, ...)`, which is the intended behaviour for broadcast scenarios (e.g. multiple UI panels watching the same job).
