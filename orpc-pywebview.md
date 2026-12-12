# oRPC + pywebview: typed RPC with real-time streaming for desktop apps

A complete guide to wiring a Python backend to a React frontend inside a pywebview desktop app — no HTTP
server, no WebSockets, full end-to-end type safety.

This document describes the bridge **as it exists in this repository**: `orpc_bridge/` on the Python side and
`frontend/src/rpc/` on the TypeScript side. Every path, name, signature and default below is the one in the
code at `main`. Where the guide shows code, that code is the real code (or a trimmed copy of it) — copy it and
it works.

---

## Why this stack

pywebview embeds a system WebView and exposes a Python class as `window.pywebview.api`. Every public method
becomes an async JavaScript function that calls directly into Python. Combined with oRPC's contract-first
approach, you get:

- **Type-safe procedures** — the TypeScript contract (`frontend/src/rpc/contract.ts`) and the Python pydantic
  models (`src/domain/models/`) are aligned; a mismatch fails the type check or the call.
- **Real-time streaming** — procedures that return an async iterator on the JS side, backed by pywebview 6's
  shared state channel (`window.state`) instead of SSE or WebSockets.
- **No server** — zero HTTP infrastructure; works offline from a local file.

---

## Prerequisites

Versions are the ones this repository pins.

| Tool                           | Version        | Notes                                                                    |
| ------------------------------ | -------------- | ------------------------------------------------------------------------ |
| Python                         | 3.11+          | `pyproject.toml`: `requires-python = ">=3.11"`; ruff targets `py311`      |
| pywebview                      | 6.2.1+         | Shared state (`Window.state`) is a pywebview 6 feature                    |
| pydantic                       | 2.14.4+        | Input validation and response serialisation                              |
| Node.js                        | 22.18+ (22.24 tested) | `node --test` runs the `.ts` suite directly via type stripping      |
| Bun                            | any recent     | `Taskfile.yml` uses `bun install` / `bun run`; npm works too              |
| `@orpc/client`                 | 2.0.0-beta.55  | `createORPCClient`, `AsyncIteratorClass`                                 |
| `@orpc/contract`               | 2.0.0-beta.55  | `oc` builder, `asyncIteratorObject`, `RouterContractClient`               |
| `@orpc/tanstack-query`         | 2.0.0-beta.55  | `createRouterUtils` (the `orpc` helpers in `frontend/src/rpc/index.ts`)  |
| `zod`                          | 4.6.7+         | Schema validation in the contract                                        |
| TypeScript / Vite / oxlint     | 7.0.2 / 8.3.6 / 1.90.0 | `tsc -b --noEmit`, `vite build`, `oxlint`                       |

---

## Project layout

```
.
├── main.py                          ← composition root: hub → Api → window → webview.start()
├── orpc_bridge/                     ← copy this package once; never edit per-app
│   ├── __init__.py                  ← re-exports the public surface
│   ├── protocol.py                  ← descriptor / envelope / frame shapes
│   ├── hub.py                       ← SubscriptionHub + push_state
│   ├── bridge.py                    ← Bridge base class (register/procedure/stream, sub_ready/sub_cancel)
│   └── README.md                    ← five-step version of this guide
├── src/
│   ├── domain/models/
│   │   ├── requests.py              ← Wire base + validate() + input models
│   │   └── responses.py             ← output models
│   └── presentation/
│       ├── api.py                   ← Api(Bridge): the app's procedures (window.pywebview.api)
│       └── event_push.py            ← domain → wire mapping (CounterBroadcaster, ClockPusher)
├── frontend/
│   ├── src/
│   │   ├── pywebview.d.ts           ← copy once; ambient window type
│   │   ├── pywebview-state.ts       ← copy once; onStateChange / readState
│   │   ├── main.tsx                 ← QueryClient + wait for `pywebviewready`
│   │   ├── App.tsx                  ← the demo UI
│   │   └── rpc/
│   │       ├── pywebview-core.ts    ← copy once; transport core (calls, retry, timeouts, frame routing)
│   │       ├── link.ts              ← copy once; PywebviewLink, the oRPC ClientLink adapter
│   │       ├── contract.ts          ← app procedures (oRPC + Zod)
│   │       └── index.ts             ← wires link + contract → orpc client
│   └── tests/pywebview-core.test.ts ← node:test suite for the transport core
└── tests/                           ← pytest suite (bridge, protocol, API, backends, parity)
```

Files marked **copy once** have zero app-domain knowledge and do not need editing between projects:
`orpc_bridge/` as a whole, `pywebview.d.ts`, `pywebview-state.ts`, `rpc/pywebview-core.ts` and `rpc/link.ts`.

---

## Part 1 — Python side

### 1.1 `orpc_bridge/` — the reusable protocol package

Copy this directory verbatim. It has no dependencies outside the standard library. It provides three things:
the `Bridge` base class (procedure registry plus the protocol handlers the link calls), the `SubscriptionHub`
(stream bookkeeping and frame pushes), and the `protocol` module (the shapes on the wire).

`orpc_bridge/__init__.py` exports:

```python
from orpc_bridge import (
    Bridge, SubscriptionHub, push_state,
    # protocol constants
    EVENT_CLOSE, EVENT_ERROR, EVENT_MESSAGE, FRAME_STATE_KEY,
    SUB_DESCRIPTOR, SUB_DESCRIPTOR_KIND, SUB_ID_KEY,
    # protocol helpers
    envelope, frame_close, frame_error, frame_message, is_descriptor, subscription_descriptor,
)
```

**`push_state(window, key, value) -> bool`**

Signature:

Assigns any value to a top-level key on `window.state`. pywebview JSON-serialises it and fires a `"change"`
event on `pywebview.state` in JS. Thread-safe; failures are logged, never raised. Returns `True` when the
assignment reached pywebview, `False` when there is no window or the assignment failed.

```python
def push_state(window: Any, key: str, value: Any) -> bool
```

**`class SubscriptionHub`** — the full public surface, written as signatures (the implementation is in
`orpc_bridge/hub.py`):

```python
class SubscriptionHub:
    _serializable = False            # pywebview will not walk into the hub

    def __init__(
        self,
        window: Any = None,
        *,
        ready_timeout: float = 10.0,  # DEFAULT_READY_TIMEOUT
        max_pending: int = 1024,      # DEFAULT_MAX_PENDING
    ) -> None

    @property
    def window(self) -> Any                          # the window currently pushed to (may be None)

    # ── window ──
    def attach(self, window) -> None                 # call after webview.create_window

    # ── lifecycle ──
    def open(self, topic: str) -> dict               # {"$orpc": "subscription", "id": "<uuid>"}
    def mark_ready(self, sub_id: str) -> dict        # {"ready": True} | {"ready": False, "reason": ...}
    def wait_ready(self, topic: str, timeout: float | None = None) -> bool
    def cancel(self, sub_id: str) -> dict            # {"cancelled": True}; expose as Bridge.sub_cancel
    def is_active(self, sub_id: str) -> bool
    def pending_frames(self, sub_id: str) -> int
    def topics(self) -> list[str]                    # introspect active topics

    # ── frame publishing ──
    def publish(self, topic, data) -> None           # push a "message" frame to every subscriber
    def fail(self, topic, message) -> None           # push an "error" frame + drop the subscriptions
    def close(self, topic) -> None                   # push a "close" frame + drop the subscriptions
    def push(self, key: str, value) -> bool          # push_state(self.window, key, value)
```

`wait_ready` blocks until at least one subscription of the topic confirms readiness, and returns `False` when
the topic has no subscription left or `timeout` elapses (default `ready_timeout`, 10 s). `mark_ready` is what
the link calls: it flushes the frames queued for that subscription and reports `{"ready": False,
"reason": "unknown-subscription"}` for an id the hub no longer holds (so a dead stream cannot hang the JS
iterator).

**Delivery rules** (they are the reason the handshake exists):

- A frame for a subscription that has not confirmed readiness is **queued**, not written: the JS consumer
  installs its frame handler only after the procedure call returns, so anything written earlier is written to
  nobody. Queued frames are flushed in order by `mark_ready`, or by `attach` for an already-ready
  subscription.
- The queue is bounded by `max_pending`. A consumer that never shows up cannot grow the hub's memory without
  limit; the subscription is dropped with a warning instead.
- A frame the window refuses (the window is gone) drops its subscription.
- Terminal frames (`close`/`fail`) are delivered best-effort and drop the subscription immediately, so
  `topics()` never reports a dead stream.
- `publish` checks `json.dumps` first. A value pywebview cannot encode is reported to the consumer as an
  `error` frame instead of killing the stream silently.

The hub is thread-safe and can be called from worker threads. State writes happen outside the lock, so a slow
window never blocks a worker that is opening or closing a stream.

**`class Bridge`** — the object you hand to `webview.create_window(js_api=...)`. Subclass it, or register
procedures on an instance. Signatures (implementation in `orpc_bridge/bridge.py`):

```python
class Bridge:
    hub: SubscriptionHub

    def __init__(self, hub: SubscriptionHub | None = None)   # defaults to SubscriptionHub()

    # ── Python-side only (_serializable = False) ──
    def attach_window(self, window) -> None          # hub.attach(window); call after create_window
    def push(self, key: str, value) -> bool          # non-RPC state push
    def register(self, name: str, fn) -> None        # expose fn as procedure `name`
    def procedure(self, fn=None, *, name=None)       # decorator form of register
    def stream(self, fn=None, *, name=None)          # decorator: generator → streaming procedure
    def names(self) -> list[str]                     # registered procedure names

    # ── protocol handlers (called by the JS link) ──
    def sub_ready(self, sub_id: str) -> dict         # hub.mark_ready(sub_id)
    def sub_cancel(self, sub_id: str) -> dict        # hub.cancel(sub_id)
```

Everything pywebview can see becomes a JavaScript method, so the plumbing is marked `_serializable = False`
(pywebview's own opt-out) and stays Python-side. What is left is the procedures plus `sub_ready` and
`sub_cancel`. `@bridge.stream` runs the generator on a daemon thread: it waits for readiness, publishes every
yielded value as a `message` frame, sends `close` when the generator returns and `error` when it raises, and
stops as soon as the subscription is cancelled.

**Protocol constants** (`orpc_bridge/protocol.py`):

| Name                     | Value             | Meaning                                                          |
| ------------------------ | ----------------- | ---------------------------------------------------------------- |
| `SUB_DESCRIPTOR`         | `"$orpc"`         | namespaced marker key in the descriptor returned by `open()`      |
| `SUB_DESCRIPTOR_KIND`    | `"subscription"`  | value of that key that marks a subscription                       |
| `SUB_ID_KEY`             | `"id"`            | key holding the subscription id inside a descriptor               |
| `FRAME_STATE_KEY`        | `"orpc_frame"`    | `window.state` key carrying frame envelopes to JS                 |
| `SEQ_KEY`                | `"seq"`           | envelope field holding the per-subscription frame counter         |
| `EVENT_MESSAGE`          | `"message"`       | one yielded value                                                 |
| `EVENT_ERROR`            | `"error"`         | stream failed                                                     |
| `EVENT_CLOSE`            | `"close"`         | normal completion                                                 |

Builders: `frame_message(data)`, `frame_error(message)`, `frame_close()`, `envelope(sub_id, seq, frame)`,
`subscription_descriptor(sub_id)`, and `is_descriptor(value) -> bool`.

### 1.2 Wire shapes — `src/domain/models/`

One module per app. `requests.py` holds the `Wire` base, the `validate()` helper and one input model per
procedure that takes arguments; `responses.py` holds one output model per procedure return type.

```python
"""Request models.

Mirrors frontend/src/rpc/contract.ts input schemas. The oRPC link delivers
each procedure input as a single dict; the Api controller validates it with
these pydantic models before delegating to the application services.
"""

from typing import Any, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class Wire(BaseModel):
    """Base model for procedure inputs."""

    model_config = ConfigDict(populate_by_name=True)


TWire = TypeVar("TWire", bound=Wire)


def validate(model: type[TWire], payload: Any) -> TWire:
    """Validates or raises a one-line ValueError."""
    try:
        return model.model_validate(payload or {})
    except ValidationError as error:
        parts = [
            f"{'.'.join(str(loc) for loc in item['loc'])}: {item['msg']}" for item in error.errors()
        ]
        raise ValueError("; ".join(parts)) from error


# ─── Inputs ───────────────────────────────────────────────────────────────────


class AnalyzeTextRequest(Wire):
    text: str


class FibonacciRequest(Wire):
    n: int = Field(ge=0)


class StatsRequest(Wire):
    numbers: list[float]


class NotificationRequest(Wire):
    message: str
```

```python
"""Response models."""

from typing import Any

from pydantic import BaseModel, ConfigDict

from .enums import BackendType


class MessageResponse(BaseModel):
    """Response model for greeting messages."""

    message: str
    timestamp: str
    backend: BackendType
    count: int
    state: dict[str, Any] | None = None

    model_config = ConfigDict(use_enum_values=True)
```

Serialise with `model.model_dump()` — plain field names, so the wire keys are **snake_case**
(`time_ms`, `python_version`, `avg_word_length`) and the Zod schemas in `contract.ts` use the same names. The
`ValueError` from `validate()` reaches the JS caller as a rejected promise, so a bad input fails loudly with
one readable line instead of a pydantic traceback. `BackendType` is a `StrEnum` (`RUST = "Rust 🦀"`,
`PYTHON = "Python 🐍"`), and `use_enum_values=True` is what puts its value on the wire as a plain string.

### 1.3 `src/presentation/api.py` — the exposed API class

The app's controller subclasses `orpc_bridge.Bridge`, so `sub_ready`, `sub_cancel`, `attach_window` and
`push` come for free and only the app's own procedures are written here. A minimal one looks like this:

```python
import webview

from orpc_bridge import Bridge, SubscriptionHub


class Api(Bridge):
    def __init__(self, hub: SubscriptionHub | None = None):
        super().__init__(hub)                  # stores self.hub
        self._window: webview.Window | None = None

    def attach_window(self, window: webview.Window) -> None:
        self._window = window
        super().attach_window(window)          # hub.attach(window)

    def get_message(self) -> dict:             # no input: the link passes no argument
        return {"message": "hello"}

    def watch_counter(self, payload: dict | None = None) -> dict:
        return self.hub.open(topic="counter")  # {"$orpc": "subscription", "id": "<uuid>"}
```

The real controller (`src/presentation/api.py`) is the same shape with the app's services behind it: one
method per contract procedure, `validate()` on every input, `model_dump()` on every output, and
`watch_counter` returning `self._counter_stream.subscribe()`. It overrides `attach_window` to also start the
clock:

```python
    def attach_window(self, window: webview.Window) -> None:
        """Stores the main window, lets the hub push frames to it, and starts
        the server_time state push.

        Call once after webview.create_window(js_api=self).
        """
        self._window = window
        super().attach_window(window)
        self._clock.start()
```

A procedure that takes input declares `payload: dict | None = None` and validates it. Beyond subclassing,
`Bridge` offers two more ways to expose a procedure:

```python
bridge = Bridge()

@bridge.procedure                       # decorator form of register()
def add(payload=None):
    return {"sum": payload["a"] + payload["b"]}

@bridge.stream                          # a generator becomes an AsyncIterator in JS
def ticks(payload=None):
    yield {"tick": 1}
    yield {"tick": 2}

bridge.register("echo", lambda payload=None: payload)   # or plain registration
```

> **Important:** pywebview does not expose methods whose names start with an underscore, and `Bridge` uses
> that: `_serializable = False` on `register`, `procedure`, `stream`, `names`, `attach_window` and `push`
> keeps the plumbing out of `window.pywebview.api`. The handlers the link calls are `sub_ready` and
> `sub_cancel` — public, non-underscore names.

### 1.4 Publishing frames from worker threads — `src/presentation/event_push.py`

`event_push.py` is the single place that maps domain events to the wire; `api.py` never calls
`hub.publish` itself. Anywhere in your domain code — from a background thread, task, or callback — the
pattern is always: wait for readiness, publish, then exactly one terminal frame.

```python
class CounterBroadcaster:
    """Fans the live counter value out to every active oRPC subscription.

    The watch_counter procedure subscribes via subscribe(); every backend
    increment is broadcast() to all open subscriptions as a "message" frame
    carrying the new counter value. Topics whose subscription was cancelled
    are pruned on broadcast, so the set never outlives its consumers.

    Replay on subscribe: subscribe() also schedules one publish of the
    current counter value, delivered only after the JS link confirmed
    readiness (hub.wait_ready). A freshly loaded or refreshed UI therefore
    shows the persisted backend counter immediately, without waiting for
    the next increment.
    """

    def __init__(self, hub: SubscriptionHub, count_reader: Callable[[], int]) -> None:
        self._hub = hub
        self._count_reader = count_reader
        self._lock = threading.Lock()
        self._topics: set[str] = set()

    def subscribe(self) -> dict:
        """Opens a subscription topic and returns the link descriptor.

        Return this dict directly from the streaming procedure.
        """
        topic = str(uuid.uuid4())
        with self._lock:
            self._topics.add(topic)
        descriptor = self._hub.open(topic=topic)
        # Daemon thread: replays the current value once the consumer exists.
        threading.Thread(target=self._replay, args=(topic,), daemon=True).start()
        return descriptor

    def broadcast(self, count: int) -> None:
        """Publishes the new counter value to every still-active topic."""
        active = set(self._hub.topics())
        with self._lock:
            self._topics &= active
            topics = sorted(self._topics)
        for topic in topics:
            self._hub.publish(topic, count)

    def _replay(self, topic: str) -> None:
        """Publishes the current counter value once the link is ready.

        Returns silently when the subscription is cancelled or readiness
        never arrives — nothing to replay to in that case. A reader failure
        is reported to the consumer as an error frame: staying quiet would
        leave the JavaScript iterator waiting for a frame forever.
        """
        if not self._hub.wait_ready(topic):
            return
        try:
            current = self._count_reader()
        except Exception as exc:
            logger.exception("Counter replay failed for topic %s", topic)
            self._hub.fail(topic, str(exc) or type(exc).__name__)
            return
        self._hub.publish(topic, current)
```

Terminal frames, from any thread (`hub` is the `SubscriptionHub`, `topic` the string you passed to `open`):

```python
hub.close(topic)                 # normal completion → "close" frame, subscription dropped
hub.fail(topic, "went wrong")    # failure           → "error" frame, subscription dropped
```

`publish`/`fail`/`close` are the only way frames leave Python. A generator exposed with `@bridge.stream` gets
all of this for free: `Bridge._pump` waits for readiness, checks `is_active` before every value, publishes
each one, and sends exactly one terminal frame (`close` on return, `error` on raise).

For non-subscription pushes (push-only state such as notifications or a clock) use `push_state`, or
`hub.push` from code that already holds the hub — `ClockPusher` in `event_push.py` pushes the `server_time`
key that way once a second:

```python
from orpc_bridge import push_state

# `window` is the object webview.create_window() returned.
push_state(window, "notification", {"text": "Build finished", "level": "ok"})
```

### 1.5 `main.py` — composition root

The wiring order matters: build the hub, hand it to the API object, create the window with `js_api=api`, then
attach the window (which is what lets the hub start pushing) before `webview.start()`.

```python
    container = DependencyContainer()

    # Create API instance with the oRPC subscription hub wired in.
    # The keyword arguments are the package defaults, written out so the wiring
    # is visible here: keep them in sync with orpc_bridge.hub.DEFAULT_READY_TIMEOUT
    # (10.0 s) and DEFAULT_MAX_PENDING (1024 frames).
    hub = SubscriptionHub(ready_timeout=10.0, max_pending=1024)
    api = Api(container, hub)
```

```python
    dist_path = Path(__file__).parent / "dist" / "index.html"

    if dist_path.exists():
        _window = webview.create_window(
            "Hello World Desktop App",
            url=str(dist_path),
            js_api=api,
            width=900,
            height=750,
            resizable=True,
            frameless=False,
        )
        if _window is None:
            raise SystemExit("Failed to create window")
        api.attach_window(_window)
```

`Api.attach_window` overrides `Bridge.attach_window` to also start the clock, so the app never calls
`hub.attach` twice — calling it again is safe anyway (it replaces the window and flushes what was queued for
ready subscriptions).

---

## Part 2 — TypeScript / React side

### 2.1 Ambient type declaration (`frontend/src/pywebview.d.ts`)

Copy this file once. It declares `window.pywebview` globally so every module in the project can access it
without casting.

```typescript
declare global {
  interface Window {
    pywebview?: {
      /** Python Api methods; index signature keeps this app-agnostic. */
      api: {
        [method: string]: (...args: unknown[]) => Promise<unknown>;
      };
      /** Shared-state proxy over an EventTarget (pywebview 6+). */
      state?: EventTarget & Record<string, unknown>;
      platform?: string;
      token?: string;
    };
  }
}

export {};
```

`window.pywebview.api` is **not** guaranteed to exist on `window.onload` — subscribe to the window-level
`pywebviewready` event, or check `window.pywebview?.api` first (that is what `usePywebViewReady` in
`frontend/src/main.tsx` does, because in a packaged build the API is often injected before React mounts).

### 2.2 Generic state module (`frontend/src/pywebview-state.ts`)

Copy this file once. It wraps pywebview's state proxy into two domain-neutral primitives and hard-codes no key
names.

The two exports are `onStateChange(key: string, listener: (value: unknown) => void): () => void` —
subscribe to one key, get an unsubscribe function back — and `readState(key: string): unknown` — the current
value, for state that may have been set before you subscribed.

`pywebview.state` is a Proxy over an `EventTarget`. When Python assigns `window.state.key = value`, the value
is JSON-decoded and a `"change"` `CustomEvent` fires on the proxy with `detail = { key, value }`. The shared
`"change"` listener is wired lazily on first use and retried on `"pywebviewready"` if pywebview is not ready
yet. A listener that throws is swallowed, so one faulty subscriber cannot break the shared dispatcher.
`onStateChange` does not deliver the current value — call `readState(key)` once if a pre-existing value
matters.

### 2.3 `rpc/link.ts` — the transport (`PywebviewLink`)

Copy `rpc/link.ts` **and** `rpc/pywebview-core.ts` once; they are one unit. `pywebview-core.ts` has no
imports at all (so `node --test` can run it directly) and holds every decision about how a call reaches
Python and how frames are routed. `link.ts` is the thin `ClientLink<ClientContext>` adapter that wires the
core to `@orpc/client` and to pywebview's `window`.

**How it works:**

1. **API lookup:** `resolveApi(getApi, retry)` waits for `window.pywebview.api`, retrying per `retry`; it
   throws `BridgeNotReadyError` when the API never appears.
2. **Regular call:** `resolveMethodName(path, api, resolveMethod)` maps the procedure path to a bridge method
   (the dotted path first, else the last segment), then `callMethod` awaits `api[method](input)`. `undefined`
   input means "no input" and the argument is left out; `null` is a value the caller chose to send and is
   passed through. A missing method throws `BridgeMethodError`; a timeout throws `BridgeTimeoutError` and an
   abort throws `BridgeAbortError` (a subclass, so a handler for the timeout still catches it). An already
   aborted signal is rejected before the API lookup starts.
3. **Streaming call:** if the result is `{ "$orpc": "subscription", "id": "<id>" }`, the link calls
   `createFrameSource({...})` and wraps it in `AsyncIteratorClass(() => source.next(), () => source.close())`.
   That namespaced descriptor is the **only** accepted shape. Any other shape that reaches for the same
   namespace — a `$orpc` value other than `"subscription"`, or a descriptor without a string `id` — throws
   `BridgeProtocolError` with a message naming the expected shape, instead of being handed back as an
   ordinary value.
4. **Frame routing:** `createFrameSource` subscribes with `onStateChange(frameStateKey, ...)` and ignores
   envelopes whose `id` is not its own; `{ id, seq, frame }` envelopes pushed by the hub reach the iterator
   that owns the id.
5. **Handshake:** right after installing its handler — and after `awaitState()` resolved, so the state
   channel is listening — it calls `api[readyMethod](id)`. An ack of
   `{ ready: false, reason }` ends the iterator with an error, and so does a bridge that has no such method —
   staying quiet would leave `next()` pending forever.
6. **Cancellation:** when the iterator's `return()` or the `AbortSignal` fires, the link calls
   `api[cancelMethod](id)` so Python stops producing frames. Giving up for any other reason (buffer
   overflow, readiness timeout, a frame it cannot parse) cancels too, because Python would otherwise keep
   writing into a subscription nobody reads.

**Options** — `LinkOptions` is defined in `rpc/pywebview-core.ts` and re-exported from `rpc/link.ts`. Every
name, the state key, the subscription marker and the timeouts are options; nothing is hard-coded in the
transport. `DEFAULT_LINK_OPTIONS` in the core holds the defaults, and `new PywebviewLink()` merges them with
whatever you pass.

| Option                  | Type                              | Default                          | Meaning                                                                                     |
| ----------------------- | --------------------------------- | -------------------------------- | ------------------------------------------------------------------------------------------- |
| `getApi`                | `() => BridgeApi \| undefined`    | `window.pywebview?.api`          | where the pywebview API object comes from                                                    |
| `resolveMethod`         | `(path, api) => string`           | dotted path, else last segment   | procedure path → bridge method name                                                          |
| `subscribeState`        | `(key, listener) => () => void`   | `onStateChange`                  | state-key subscription primitive (pywebview's shared state)                                  |
| `frameStateKey`         | `string`                          | `"orpc_frame"`                   | state key carrying frame envelopes                                                           |
| `subKey`                | `string`                          | `"$orpc"`                        | descriptor marker key                                                                        |
| `subValue`              | `string`                          | `"subscription"`                 | descriptor marker value                                                                      |
| `readyMethod`           | `string \| null`                  | `"sub_ready"`                    | readiness method; `null` skips the handshake                                                 |
| `cancelMethod`          | `string \| null`                  | `"sub_cancel"`                   | cancellation method; `null` disables it                                                      |
| `callTimeoutMs`         | `number`                          | `0`                              | reject a regular call after this many ms; `0` waits forever                                   |
| `streamReadyTimeoutMs`  | `number`                          | `15000`                          | reject a stream that neither confirms readiness nor yields a frame within this many ms; `0` disables the guard |
| `retry`                 | `RetryPolicy \| false`            | `{ attempts: 2, delayMs: 100 }`  | retry a call made before pywebview injected the API (`attempts` = extra attempts; `false` = one attempt, no retry) |
| `maxBufferedFrames`     | `number`                          | `1024`                           | buffered frames allowed for a slow consumer before the stream errors                          |
| `onFrameGap`            | `(gap: FrameGap) => void`         | `console.warn`                   | called when the sequence numbers of a stream skip a frame                                     |
| `awaitState`            | `() => Promise<void>`             | `stateChannelReady`              | the handshake waits for this, so no frame is flushed before the channel is listening           |

`FrameGap` is `{ streamId: string; expected: number; received: number }`.

```typescript
import { createORPCClient } from "@orpc/client";
import { PywebviewLink } from "./rpc/link";

const link = new PywebviewLink({
  readyMethod: "sub_ready",
  cancelMethod: "sub_cancel",
  frameStateKey: "orpc_frame",
  callTimeoutMs: 0,          // 0 = wait forever
  streamReadyTimeoutMs: 15_000,
});
const client = createORPCClient(link);
```

Other guarantees `createFrameSource` gives the link: the state listener and the abort listener are released
on close (and `close()` is idempotent), an already-aborted signal closes the stream immediately, a slow
consumer gets a bounded buffer rather than unbounded memory (`maxBufferedFrames: 0` means unbounded, like the
timeouts), a gap in `seq` is reported instead of silently losing a frame while a repeated number is dropped
as a duplicate, a frame it cannot understand ends the stream with `BridgeProtocolError`, concurrent `next()`
calls all settle, and every way of giving up on a stream also calls `sub_cancel`. Buffered values are
delivered **before** an error is thrown, so a stream that failed halfway still yields what it produced.

### 2.4 `rpc/contract.ts` — procedure definitions

One file per app. Define every procedure with oRPC's `oc` builder and Zod. Names are `snake_case` on both
sides and must match the Python method names exactly.

```typescript
import { asyncIteratorObject, oc } from "@orpc/contract";
import { z } from "zod";

const MessageOutput = z.object({
  message: z.string(),
  timestamp: z.string(),
  backend: z.string(),
  count: z.number().int(),
  state: z.record(z.string(), z.unknown()).nullable().optional(),
});

const TextAnalysisOutput = z.object({
  analysis: z.object({
    characters: z.number().int(),
    words: z.number().int(),
    lines: z.number().int(),
    unique_words: z.number().optional(),
    avg_word_length: z.number().optional(),
  }),
  backend: z.string(),
});

// ── procedures ────────────────────────────────────────────────────────────────

const get_message = oc.output(MessageOutput);

const analyze_text = oc
  .input(z.object({ text: z.string().min(1) }))
  .output(TextAnalysisOutput);

/**
 * Streaming procedure — Python returns { "$orpc": "subscription", id }, the link
 * converts it to an AsyncIterator<number>.
 */
const watch_counter = oc.output(asyncIteratorObject(z.number().int()));

export const contract = { get_message, analyze_text, watch_counter };
```

A procedure with no input has no `.input(...)` at all — the link then calls the bridge method with no
argument. The full contract in this app is `get_message`, `increment_counter`, `analyze_text`,
`calculate_fibonacci`, `calculate_stats`, `get_system_info`, `get_rust_info`, `watch_counter`,
`show_notification`, `close_app`.

> **Naming:** procedure names in the contract must exactly match the Python method names on the `Api` class
> (snake_case). The default resolver tries the dotted path first, so a nested router (`["posts", "list"]` →
> `posts.list`) works too, falling back to the last segment.

### 2.5 `rpc/index.ts` — the wired client

This is the one place the link is constructed. The options are written out with their documented defaults so
the wiring is visible to anyone copying the file; `getApi`, `resolveMethod`, `subscribeState` and `onFrameGap`
keep their built-in defaults (they are functions, not values).

```typescript
import { createORPCClient } from "@orpc/client";
import type { RouterContractClient } from "@orpc/contract";
import { createRouterUtils } from "@orpc/tanstack-query";

import { contract } from "./contract";
import { PywebviewLink } from "./link";

export { contract } from "./contract";
// The transport is reusable: another app can build its own client with
// `createORPCClient(new PywebviewLink({...}))` and its own contract.
export { PywebviewLink } from "./link";
export type { LinkOptions } from "./link";
export {
  BridgeMethodError,
  BridgeNotReadyError,
  BridgeProtocolError,
  BridgeTimeoutError,
} from "./pywebview-core";

// The link options are written out with their documented defaults (see
// `DEFAULT_LINK_OPTIONS` in ./pywebview-core) so the wiring is visible here.
// Same behaviour as `new PywebviewLink()`: every value below is the default.
// The function-valued options (getApi, resolveMethod, subscribeState,
// onFrameGap) keep their built-in defaults.
export const client: RouterContractClient<typeof contract> = createORPCClient(
  new PywebviewLink({
    readyMethod: "sub_ready",
    cancelMethod: "sub_cancel",
    frameStateKey: "orpc_frame",
    subKey: "$orpc",
    subValue: "subscription",
    callTimeoutMs: 0,
    streamReadyTimeoutMs: 15_000,
    maxBufferedFrames: 1024,
    retry: { attempts: 2, delayMs: 100 },
  }),
);

/** TanStack Query utils derived from the oRPC client. */
export const orpc = createRouterUtils(client);
```

`client` is the raw typed client; `orpc` is the TanStack Query wrapper (`orpc.analyze_text.mutationOptions()`
and friends). Both come from the same link.

### 2.6 Using the client in React

**Regular call** (a zero-input procedure still passes `undefined` as its first argument, because oRPC's
signature is `(input, options)`):

```typescript
import { client } from "./rpc";

const message = await client.get_message(undefined);
console.log(message.message, message.backend);

const analysis = await client.analyze_text({ text: "hello world" });
console.log(analysis.analysis.words);
```

**Streaming call:**

```typescript
const stream = await client.watch_counter(undefined, { signal: abort.signal });
// stream is an AsyncIterator<number>

for await (const value of stream) {
  setCount(value);
}
```

**With cancellation (React `useEffect`)** — this is the pattern `App.tsx` uses:

```typescript
useEffect(() => {
  const abort = new AbortController();

  async function run() {
    try {
      const stream = await client.watch_counter(undefined, { signal: abort.signal });
      for await (const value of stream) {
        if (abort.signal.aborted) break;
        receiveCounter(value);
      }
    } catch (e) {
      if (!abort.signal.aborted) setError(String(e));
    }
  }

  void run();
  return () => abort.abort(); // cleans up on unmount; calls api.sub_cancel
}, []);
```

**Subscribing to non-RPC state pushes** (e.g. `server_time`, notifications):

```typescript
import { onStateChange, readState } from "./pywebview-state";

useEffect(() => {
  const unsubscribe = onStateChange("server_time", (value) => {
    setClock(String(value));
  });
  // Drain any value set before the component mounted
  const existing = readState("server_time");
  if (existing) setClock(String(existing));

  return unsubscribe;
}, []);
```

---

## Part 3 — Full protocol reference

### Regular procedure flow

```
JS: client.get_message(undefined)
  → PywebviewLink.call(["get_message"], undefined, options)
  → resolveApi(getApi, retry)                     ← waits for window.pywebview.api
  → resolveMethodName(["get_message"], api) = "get_message"
  → callMethod(api, "get_message", undefined, { timeoutMs: 0, signal })
  → api["get_message"]()                          ← no argument: input was undefined
  → Api.get_message()                             ← Python thread
  → MessageResponse(...).model_dump()
  → {"message": "...", "timestamp": "...", "backend": "Rust 🦀", "count": 3, "state": null}
JS receives a plain object; oRPC validates it against the output Zod schema.
```

### Streaming procedure flow

```
JS: client.watch_counter(undefined, { signal })
  → PywebviewLink.call(["watch_counter"], undefined, options)
  → api["watch_counter"]()
  → Api.watch_counter()
  → CounterBroadcaster.subscribe()
  → hub.open(topic="<uuid>")
  → {"$orpc": "subscription", "id": "uuid-1234"}

Link detects {"$orpc": "subscription", "id": "uuid-1234"}
  → createFrameSource({ id: "uuid-1234", api, subscribeState: onStateChange,
                        frameStateKey: "orpc_frame", readyMethod: "sub_ready", ... })
  → onStateChange("orpc_frame", ...)              ← frame handler installed
  → api["sub_ready"]("uuid-1234")                 ← handshake: handler is live
  → returns AsyncIteratorClass

Python worker thread (the replay thread CounterBroadcaster.subscribe started):
  → hub.wait_ready("<uuid>")                      ← blocks until sub_ready (10 s by default)
  → hub.publish("<uuid>", 7)
  → push_state(window, "orpc_frame", {"id": "uuid-1234", "seq": 1, "frame": {"event": "message", "data": 7}})
  → window.state.orpc_frame = <dict>              ← pywebview propagates to JS
  → pywebview.state fires "change"
  → the dispatcher routes to the handler for "uuid-1234"
  → queue.push({ done: false, value: 7 })
  → AsyncIteratorClass.next() resolves

Later, the user clicks Increment:
  → api["increment_counter"]() → Api.increment_counter()
  → CounterBroadcaster.broadcast(n) → hub.publish(topic, n) → seq 2 → another "message" frame

Python worker thread (completion or failure):
  → hub.close("<uuid>")  → {"id": "uuid-1234", "seq": 3, "frame": {"event": "close"}}
  → iterator queue.push({ done: true }) → for-await loop ends
  → hub.fail("<uuid>", "boom") → {"event": "error", "data": "boom"} → the iterator throws

JS cancellation:
  → abort.abort() or iterator.return()
  → close(): finish() releases the state listener, then api["sub_cancel"]("uuid-1234")
  → Bridge.sub_cancel("uuid-1234")
  → hub.cancel("uuid-1234")                       ← removes from _subs; wait_ready releases
  → no more frames, and no terminal frame is sent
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
normal return, `error` after a raise — never both, never none, nothing after it). `hub.close` and `hub.fail`
drop the subscription as they emit it, so nothing can follow. Cancellation is not a terminal frame:
`sub_cancel` means the consumer is gone, so Python stops producing and sends nothing.

`seq` is monotonic per subscription. It is not decoration: pywebview skips a state assignment whose value
equals the current one (`webview/state.py`, `_set_state_value`), so two identical payloads in a row would
otherwise collapse into a single frame. The JS iterator drains buffered values before it throws, so a stream
that fails halfway still delivers what it produced. The link also watches the numbers: a gap is reported
through `onFrameGap` (`console.warn` by default) instead of disappearing silently — it is detected, not
repaired.

### State key registry

| Key          | Python writer                                    | JS consumer                        | Meaning                                            |
| ------------ | ------------------------------------------------ | ---------------------------------- | -------------------------------------------------- |
| `orpc_frame` | `SubscriptionHub._broadcast` / `_deliver_all`     | `PywebviewLink` (`frameStateKey`)  | Subscription frame envelopes                       |
| `server_time`| `ClockPusher._loop` (`hub.push`)                  | `App.tsx` via `onStateChange`      | Push-only clock, once per second                   |
| Any app key  | `push_state(window, key, value)` / `hub.push`     | `onStateChange(key, cb)`           | App-defined push (notifications, file drops, etc.) |

`SERVER_TIME_KEY = "server_time"` is declared in `src/presentation/event_push.py`.

---

## Part 4 — Checklist for a new project

### Python

- [ ] Copy the `orpc_bridge` package into your project (no edits needed)
- [ ] Create `requests.py` / `responses.py` — `Wire` base, `validate()`, input models, output models
- [ ] Subclass `orpc_bridge.Bridge` (or register on an instance) with a public method for every procedure
- [ ] Every streaming procedure returns `hub.open(topic=...)`, or is a `@bridge.stream` generator
- [ ] Workers call `hub.wait_ready(topic)` before their first `hub.publish(...)`
- [ ] Every stream ends with exactly one `hub.close(topic)` or `hub.fail(topic, msg)`
- [ ] `sub_ready` and `sub_cancel` are inherited from `Bridge` — do not override them with underscore names
- [ ] In the entry point: create `SubscriptionHub(ready_timeout=10.0, max_pending=1024)`, pass it to the API
      object, then call `attach_window(window)` after `create_window`
- [ ] Pass `js_api=api` to `create_window`

### TypeScript / React

- [ ] Copy `pywebview.d.ts` into `src/`
- [ ] Copy `pywebview-state.ts` into `src/`
- [ ] Copy `rpc/pywebview-core.ts` and `rpc/link.ts` into `src/rpc/`
- [ ] Create `rpc/contract.ts` — one `oc.input(...).output(...)` per bridge method
- [ ] Use `asyncIteratorObject(EventSchema)` for streaming procedure outputs
- [ ] Create `rpc/index.ts` that exports the client (`RouterContractClient<typeof contract>`), the link
      options written out with their defaults, and the TanStack `orpc` utils
- [ ] Bootstrap: listen for `"pywebviewready"` (or check `window.pywebview?.api`) before calling any procedure
- [ ] Streaming calls: pass `undefined` as the input for a zero-input procedure and use `AbortController` for
      cleanup on unmount

### Naming discipline

- Procedure names in the contract **must match** Python method names exactly (snake_case)
- Python outputs are `model_dump()` — snake_case keys; the Zod schemas use the same names
- Input models are validated with `validate()`; the raised `ValueError` reaches JS as a rejected promise

---

## Part 5 — Common mistakes

**`__sub_cancel__` not found on `pywebview.api`**
pywebview silently drops methods whose names start with an underscore — that is what `_serializable = False`
and the leading-underscore convention are for. The handlers must be named `sub_cancel` and `sub_ready`; the
`Bridge` base class already provides them.

**Streaming iterator misses the first event(s)**
The worker published before the JS frame handler existed. The link calls `api.sub_ready(id)` right after
installing its handler; Python workers must call `hub.wait_ready(topic)` before the first `hub.publish(...)`.
Both ends must implement the handshake. A bridge that has no `sub_ready` method at all fails the stream
loudly (`bridge method "sub_ready" is missing…`); to talk to such a bridge you must disable the handshake
explicitly with `readyMethod: null` and rely on the worker's `wait_ready` timeout instead.

**Streaming iterator stalls**
Python must call `hub.close(topic)` or `hub.fail(topic, msg)` for the JS `for await` loop to end. If your
domain emits a terminal event, make sure the event sink maps it to `hub.close()`.

**A stream fails with "the only accepted subscription marker is …"**
The procedure returned an object that reaches for the subscription namespace without the accepted shape — a
wrong `$orpc` value, or a descriptor without a string `id`. The link throws `BridgeProtocolError` rather than
handing that object back as a value, because either reading would be wrong: as a value it is a bug nobody
notices, as a stream it would wait for frames that never come.

**A stream fails with "was refused by the bridge"**
`sub_ready` answered `{ ready: false }` — the id is unknown or already dropped (the window was gone, the
queue overflowed, or the stream already finished). The iterator ends with an error instead of waiting forever.

**State set before the listener is wired**
State survives page reloads. If Python sets a key before the React component mounts, `onStateChange` will miss
it. Use `readState(key)` once in `useEffect` to drain the initial value.

**`sub_cancel` called after the iterator already closed**
Harmless — the hub ignores `cancel` for unknown sub ids and still answers `{"cancelled": True}`.

**snake_case/camelCase mismatch**
The wire keys are `model_dump()` names (`time_ms`, `python_version`). The Zod field name must match exactly.
Add a test that calls `model_dump()` on a fixture and asserts the expected keys.

**Calling a zero-input procedure with an input object**
`client.get_message(undefined)` calls `api.get_message()` with no argument. Passing `{}` instead calls
`api.get_message({})`, which fails for a method declared `def get_message(self)`. Declare
`payload: dict | None = None` on any procedure that takes input.

**Multiple subscriptions on the same topic**
`hub.open(topic)` can be called multiple times with the same topic string — each call gets its own `sub_id`.
All are notified when you call `hub.publish(topic, ...)`, which is the intended behaviour for broadcast
scenarios (e.g. multiple UI panels watching the same job). `@bridge.stream` and
`CounterBroadcaster.subscribe()` each mint a fresh uuid topic per call, so two views of the same stream are
two topics, not one.

---

### Edge cases and how each one is handled

The transport is small, so its edge cases are worth naming. Everything below is
covered by a test in `tests/test_orpc_edge_cases.py` or
`frontend/tests/pywebview-core.test.ts`.

| Case | What happens |
| --- | --- |
| `undefined` input | Not sent at all: `api[method]()`, so a Python procedure's `payload` defaults to `None`. |
| `null` input | A value the caller chose to send: passed through as `None`. |
| Input the page cannot serialise | pywebview's own serialiser decides the wire (`NaN` → `null`, a cycle → the string `"[Circular Reference]"`, a function → dropped). The link does not second-guess it. |
| Output the page cannot decode | Refused where it is produced: a stream value becomes an `error` frame, a procedure result raises `TypeError`. `NaN`/`Infinity` would otherwise hang the call for ever. |
| `ValueError` from `validate()` | Reaches the page as a rejected promise whose `name` is `ValueError` and `message` is the text. |
| Any other `Exception` | Same path, with its own class name. |
| `BaseException` (`SystemExit`, `KeyboardInterrupt`) | Turned into a `RuntimeError` (procedure) or an `error` frame (stream). pywebview's bridge catches `Exception` only, so an uncaught one would leave the call unanswered or the stream open for ever. |
| `window.pywebview.api` missing | `resolveApi` retries per `retry` (2 attempts, 100 ms apart) and then throws `BridgeNotReadyError`. |
| `window.pywebview.api` replaced (reload) | Each call resolves the API again; a stream in flight keeps the object it started with and ends on the next failed frame. |
| Unknown method name | `BridgeMethodError` before anything is sent. |
| Name starting with `_` | `BridgeMethodError` that says pywebview never exposes such names; `Bridge.register` refuses it at registration time instead. |
| Nested router (`["posts","list"]`) | Resolves to the dotted method `posts.list` when it exists, else to the last segment. Two routers that both end in `list` need an explicit `resolveMethod`. |
| Abort before the call | Rejected with `BridgeAbortError` (a `BridgeTimeoutError`) and the method is never invoked. |
| Abort during the call | Rejected the same way; the abort listener is removed. |
| Abort after the call | No-op: the listener is already gone. |
| `callTimeoutMs: 0` | Waits for ever, by design. |
| A call that times out | The promise rejects; Python keeps working (pywebview cannot cancel a running call). `Promise.race` keeps the late rejection handled, so it is never reported twice. |
| Descriptor with no `id`, a non-string `id`, an empty `id`, a wrong `$orpc` value, or the removed `{"__sub__": ...}` marker | `BridgeProtocolError` naming the accepted shape. An empty id would route no frame, so it is refused too. |
| Two live streams with the same id | Out of contract: the id is minted per call. Both sources receive the frames, and a `sub_cancel` from either one stops production for both. Mint one id per call. |
| Readiness for an unknown or dropped id | `{"ready": false, "reason": "unknown-subscription"}`; the link ends the iterator with an error instead of waiting. |
| A frame with no `event`, or an unknown `event` | `BridgeProtocolError` and `sub_cancel`: the two sides disagree about the protocol, so the stream ends loudly. |
| Frames in `seq` order | Guaranteed per subscription: the number is assigned under the lock that writes the frame. A gap is reported through `onFrameGap` and still delivered; a repeated number is dropped as a duplicate. |
| Identical consecutive payloads | Both delivered: `seq` makes every envelope differ, so pywebview's equal-value skip never applies. |
| Cancel before readiness | The generator never runs; the hub drops the subscription and `wait_ready` returns `False`. |
| Cancel while producing | The worker stops before its next frame; no terminal frame is sent, because nobody is left to receive it. |
| Cancel after the terminal frame | No-op. |
| Window rejects the state write | The subscription is dropped and logged; there is no channel left to report through. |
| Slow consumer | Bounded buffer on both sides (`maxBufferedFrames` in JS, `max_pending` in Python). The JS side also calls `sub_cancel` when it overflows, so the producer stops instead of writing into nothing. |
| Consumer that never arrives | The link's `streamReadyTimeoutMs` ends the iterator with `BridgeTimeoutError` and cancels; Python's `ready_timeout` drops the subscription. |
| Many concurrent streams | One state listener per stream, routed by id; nothing is shared but the channel. |
| Page reload mid-stream | Nothing on the Python side can see it (see the limitations below). The frames are written into a page with no listener, so close the iterator on `pagehide`/`beforeunload`. |
| Same state value written twice | Not delivered again: pywebview skips a write equal to the current value. Read the current value with `readState()` instead. |
| Another state key on the same channel | Independent; only `orpc_frame` is reserved, and `hub.push` refuses it. |
| State injected after the link is created | The readiness handshake waits for `stateChannelReady()`, so no frame is flushed before the channel is listening. |
| Listener leaks | `close()` removes the state listener and the abort listener; `onStateChange`'s unsubscribe is idempotent; the state module keeps one pending `pywebviewready` listener however many callers ask. |
| `attach_window` twice | The second call only flushes frames still queued; no frame is written twice. |
| `push_state` that fails or cannot encode | Returns `False` and logs; it never raises into a worker. |
| Subscription leaks | Every path drops the subscription: terminal frame, cancel, undeliverable write, queue overflow, readiness timeout, and a generator that raises anything at all. `subscription_count()` is the leak check. |

## Limitations worth knowing

- **The JS API is trusted.** Everything exposed through `window.pywebview.api` runs with the app's full
  privileges; there is no permission layer, and the window loads local files only.
- **One window.** The hub pushes to a single window (`hub.attach` replaces it); `close_app` destroys
  `webview.windows[0]`.
- **A terminal frame cannot survive a dead channel.** If the window rejects state writes (the app is closing)
  the subscription is dropped and the JS side sees the stream stop; there is no channel left to report it
  through. A consumer that never confirms readiness is dropped the same way, and the link turns that into a
  clear timeout error instead of an iterator that waits forever.
- **A page reload is invisible to Python.** pywebview reports no reload event, and the hub's state writes keep
  succeeding into the new page, so a stream that was running keeps producing and stays registered until the
  consumer cancels it. The consumer is the only side that knows: close the iterator (or abort its signal) on
  `pagehide`/`beforeunload`. A stream that never confirms readiness is bounded instead, by `ready_timeout`
  and `max_pending`.
- **JSON numbers are doubles in the page.** An integer larger than 2^53 (a big Fibonacci result, an id from a
  Python `int`) arrives rounded. Send big integers as strings if the exact value matters.
- **`callTimeoutMs: 0` (the default) waits forever.** pywebview cannot cancel a running Python call, so the
  promise simply rejects on timeout or abort; the Python side keeps working.
- **`retry` only covers API injection.** It retries while `window.pywebview.api` is missing. It does not
  retry a call that reached Python and failed — that error is the caller's.
- **Frames share one state key.** `orpc_frame` carries one envelope at a time, so a frame lost in transit is
  detected by `seq` (and reported) but not re-sent. Bounded buffers (`max_pending` in Python,
  `maxBufferedFrames` in JS) protect memory; neither applies backpressure to the producer.
- **`wait_ready` gives up after `ready_timeout`** (10 s by default) and returns `False`; a producer must then
  stop instead of publishing into nothing.

---

## Tests that cover this

| Suite                              | Covers                                                                     |
| ---------------------------------- | -------------------------------------------------------------------------- |
| `tests/test_orpc_bridge.py`        | `SubscriptionHub`, `Bridge`, queueing, handshake, cancellation, bounds      |
| `tests/test_orpc_protocol.py`      | descriptors, envelopes, `push_state`, request validation, the clock push    |
| `tests/test_orpc_edge_cases.py`    | every edge case in the table above: undecodable values, `BaseException`, ordering, malformed ids, leaks |
| `frontend/tests/pywebview-core.test.ts` | `resolveMethodName`, `resolveApi`, `callMethod`, `createFrameSource`, gaps, timeouts, buffer bounds, malformed frames, concurrent `next()` |
| `frontend/tests/pywebview-state.test.ts` | one shared state listener, per-key routing, idempotent unsubscribe, channel readiness |

Run them with `task test` (pytest + `bun run test`), or directly: `python -m pytest tests/` and
`node --test frontend/tests/*.test.ts`.
