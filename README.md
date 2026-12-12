# oRPC + pywebview

A desktop app template that connects a **Python backend** to a **React + TypeScript frontend** inside a
[pywebview](https://pywebview.flowrl.com/) window using a **typed oRPC contract** — no HTTP server, no
WebSocket, no port to manage.

The RPC layer is a small, self-contained protocol — the `orpc_bridge/` Python package plus
`frontend/src/rpc/link.ts` — that runs on top of `window.pywebview.api`. Both halves are generic: no demo
name is hard-coded in either. Request/response procedures are plain
Python methods; streaming procedures become real `AsyncIterator`s in JavaScript, fed through pywebview 6's
shared state channel. The backend is written with Clean Architecture, and the hot paths have an optional
**Rust core** (PyO3) that the app selects at runtime.

---

## Contents

- [What it demonstrates](#what-it-demonstrates)
- [Requirements](#requirements)
- [Quick start](#quick-start)
- [Project layout](#project-layout)
- [Architecture](#architecture)
- [The RPC layer](#the-rpc-layer)
- [Reusing the bridge in another project](#reusing-the-bridge-in-another-project)
- [Build, run, test](#build-run-test)
- [Packaging a standalone build](#packaging-a-standalone-build)
- [Troubleshooting](#troubleshooting)
- [Known limitations](#known-limitations)

---

## What it demonstrates

| Capability | Where it lives |
| --- | --- |
| Typed RPC between JS and Python, contract-first | `frontend/src/rpc/contract.ts`, `src/presentation/api.py` |
| Streaming procedure (async iterator over a state channel) | `orpc_bridge/bridge.py`, `src/presentation/event_push.py` |
| Readiness handshake + cancellation so no frame is lost | `orpc_bridge/hub.py`, `frontend/src/rpc/pywebview-core.ts` |
| Push-only state (a live clock, no subscription) | `ClockPusher`, `frontend/src/pywebview-state.ts` |
| Clean Architecture in Python with dependency injection | `src/domain`, `src/application`, `src/infrastructure` |
| Optional Rust core with an identical Python fallback | `rust_core/`, `src/infrastructure/repositories/` |
| One build graph for Python, Rust and the frontend | `Taskfile.yml` |

---

## Requirements

| Tool | Version | Needed for |
| --- | --- | --- |
| Python | **3.11+** (`StrEnum` is used in the domain layer) | the app itself |
| [uv](https://docs.astral.sh/uv/) | any recent | Python dependencies, `uv run`, `uv sync` |
| [Bun](https://bun.sh/) | any recent | building the React frontend |
| [Task](https://taskfile.dev/installation/) | v3 | the build graph in `Taskfile.yml` |
| [Rust](https://rustup.rs/) | 1.99+ (edition 2024) | **optional** — the native core; without it the app runs on the pure-Python backend |

`pyproject.toml` pins `pywebview>=6.2.1`: the streaming transport relies on `Window.state`, which exists from
pywebview 6.0.

---

## Quick start

```bash
task install      # uv sync + bun install
task build        # Rust core (if cargo is installed) + React bundle into dist/
task dev          # runs the app with APP_DEBUG=1
```

`task run` starts the app without rebuilding. `task --list` shows every task.

---

## Project layout

```
.
├── main.py                        # entry point: container → Api → tray → window → webview.start()
├── Taskfile.yml                   # build graph (install / build / test / lint / format / clean)
├── build-exe.py                   # PyInstaller packaging
├── orpc_bridge/                   # reusable transport (no app names inside)
│   ├── bridge.py                  # Bridge: register procedures/streams, sub_ready/sub_cancel
│   ├── hub.py                     # SubscriptionHub: subscriptions, queueing, state pushes
│   ├── protocol.py                # descriptor + envelope + frame shapes
│   └── README.md                  # five-step guide for a new project
├── src/
│   ├── domain/                    # innermost layer: models + repository contracts
│   │   ├── models/{enums,requests,responses}.py
│   │   └── interfaces/repositories.py
│   ├── application/services/      # use cases: message, math, text analysis, system info
│   ├── infrastructure/
│   │   ├── container.py           # dependency injection + backend selection
│   │   ├── repositories/          # Rust implementations and Python fallbacks
│   │   ├── rust_wrapper.py        # typed wrapper over the PyO3 module (JSON → pydantic)
│   │   └── ui/tray_icon.py        # pystray icon, created on a daemon thread
│   ├── presentation/
│   │   ├── api.py                 # the class exposed as window.pywebview.api (a Bridge subclass)
│   │   └── event_push.py          # domain events → wire frames, plus the clock push
│   └── hello_core/                # the compiled Rust module lands here as _native.pyd / _native.so
├── rust_core/                     # PyO3 extension crate (`_native`)
├── frontend/                      # React 19 + Vite + TanStack Query
│   └── src/
│       ├── main.tsx               # QueryClient + wait for `pywebviewready`
│       ├── App.tsx                # the demo UI
│       ├── queries.ts             # TanStack Query hooks derived from the oRPC client
│       ├── pywebview-state.ts     # onStateChange / readState over pywebview state
│       └── rpc/
│           ├── pywebview-core.ts  # transport core: calls, retry, timeout, frame routing
│           ├── link.ts            # oRPC ClientLink adapter over the core
│           ├── contract.ts        # procedure contract for this app
│           └── index.ts           # the wired client
├── frontend/tests/                # node:test suite for the transport core
├── tests/                         # pytest suite (Python backend, Rust backend, protocol, parity)
└── orpc-pywebview.md              # long-form guide to the same protocol, written for reuse
```

---

## Architecture

### Runtime shape

```mermaid
flowchart LR
    subgraph WebView["pywebview window"]
        UI["React 19 + TypeScript<br/>TanStack Query"]
        Link["PywebviewLink<br/>frontend/src/rpc/link.ts"]
        State["pywebview.state proxy<br/>onStateChange / readState"]
        UI --> Link
        State --> UI
    end

    subgraph Python["Python process"]
        Api["Api<br/>src/presentation/api.py"]
        Hub["SubscriptionHub<br/>orpc_bridge/hub.py"]
        Push["CounterBroadcaster · ClockPusher<br/>src/presentation/event_push.py"]
        Svc["Application services"]
        Repo["Repositories"]
        Api --> Svc
        Svc --> Repo
        Push --> Hub
        Api --> Push
    end

    Rust["Rust core _native<br/>PyO3 cdylib"]
    Tray["pystray tray icon"]

    Link -->|"api.method(input)"| Api
    Hub -->|"state.orpc_frame = envelope"| State
    Push -->|"state.server_time"| State
    Repo -.->|"when available"| Rust
    Api --- Tray
```

Every arrow is a real call path in the code: `Link` awaits `window.pywebview.api[method]`, `Hub` writes
`window.state.orpc_frame`, `ClockPusher` writes `window.state.server_time`, and the repositories delegate to
the Rust module only when the container found it.

### Python layers

Dependencies point inward only: `presentation → application → domain ← infrastructure`. The domain imports
nothing from the outer layers, and the container is the single place that knows which implementation is live.

```mermaid
flowchart TD
    subgraph Presentation
        A["Api (Bridge) · event_push<br/>orpc_bridge package"]
    end
    subgraph Application
        B["MessageService · MathService<br/>TextAnalysisService · SystemService"]
    end
    subgraph Domain
        C["models: requests, responses, enums<br/>interfaces: ICounterRepository, ITextAnalyzer,<br/>IMathCalculator, ISystemInfoProvider"]
    end
    subgraph Infrastructure
        D["Rust*Repository / Python*Repository<br/>RustCore wrapper · DependencyContainer<br/>tray_icon"]
    end
    A --> B
    B --> C
    D --> C
    D -.->|"RustInfo / state snapshots"| A
```

```mermaid
classDiagram
    class ICounterRepository {
        <<interface>>
        +increment() int
        +get_count() int
        +get_state() dict
    }
    class ITextAnalyzer {
        <<interface>>
        +analyze(text) TextAnalysis
    }
    class IMathCalculator {
        <<interface>>
        +fibonacci(n) int
        +calculate_stats(numbers) Statistics
    }
    class ISystemInfoProvider {
        <<interface>>
        +get_system_info() SystemInfo
    }
    ICounterRepository <|.. RustCounterRepository
    ICounterRepository <|.. PythonCounterRepository
    ITextAnalyzer <|.. RustTextAnalyzer
    ITextAnalyzer <|.. PythonTextAnalyzer
    IMathCalculator <|.. RustMathCalculator
    IMathCalculator <|.. PythonMathCalculator
    ISystemInfoProvider <|.. RustSystemInfoProvider
    ISystemInfoProvider <|.. PythonSystemInfoProvider
```

### Backend selection

`DependencyContainer.__init__` tries to import `src.hello_core._native`. If that import fails, every factory
returns the pure-Python implementation and the UI reports `Python 🐍` instead of `Rust 🦀`.

```mermaid
flowchart TD
    Start["DependencyContainer()"] --> Import{"import<br/>src.hello_core._native"}
    Import -->|"ok"| RustOn["rust_available = True<br/>RustCounterRepository, RustTextAnalyzer,<br/>RustMathCalculator, RustSystemInfoProvider"]
    Import -->|"ImportError"| PyOnly["rust_available = False<br/>Python* implementations"]
    RustOn --> Api["Api(container, hub)"]
    PyOnly --> Api
    Api --> Proc["every procedure reports<br/>backend = 'Rust 🦀' | 'Python 🐍'"]
```

Both implementations must agree numerically; `tests/test_backend_parity.py` pins them to each other whenever
the Rust core is importable.

### Rust core

```mermaid
flowchart TD
    Lib["lib.rs<br/>#[pymodule] _native"] --> Pres["presentation::register"]
    Pres --> FFI["ffi::bindings<br/>12 #[pyfunction]s"]
    FFI --> App["application::services<br/>pure logic, Result&lt;T, String&gt;"]
    FFI --> Infra["infrastructure::state (Mutex&lt;Option&lt;AppState&gt;&gt;)<br/>infrastructure::system"]
    App --> Dom["domain::models<br/>serde structs"]
    Infra --> Dom
```

The 12 exported functions are `init_state`, `get_state`, `increment_counter`, `format_message`,
`analyze_text`, `batch_uppercase`, `parse_json`, `calculate_stats`, `fibonacci`, `simple_hash`,
`get_system_info` and `version_info`. The Python app uses the ones behind its repository interfaces; the rest
are available for extension.

---

## The RPC layer

### Procedures

Procedure names are `snake_case` on both sides: the link resolves a contract path to a bridge method and
calls `window.pywebview.api[thatName](input)`. The default resolver tries the dotted path (`["posts","list"]`
→ `posts.list`) and falls back to the last segment, so a flat router keeps working unchanged; pass
`resolveMethod` to use your own naming rule.

| Procedure | Input | Output | Notes |
| --- | --- | --- | --- |
| `get_message` | — | `{message, timestamp, backend, count, state?}` | read-only: never advances the counter or the state snapshot |
| `increment_counter` | — | `{count, state?, backend}` | advances the counter and broadcasts to `watch_counter` subscribers |
| `analyze_text` | `{text}` | `{analysis: {characters, words, lines, unique_words, avg_word_length}, backend}` | characters are Unicode scalar values, not bytes |
| `calculate_fibonacci` | `{n}` (0–93) | `{result, time_ms, backend}` | both backends reject `n > 93` with `Number too large (max 93)` |
| `calculate_stats` | `{numbers: number[]}` | `{stats: {count, mean, stdev}, backend}` | `stdev` is the sample deviation (n−1), `0.0` for a single value |
| `get_system_info` | — | `{os, arch, python_version}` | `python_version` is filled on both backends |
| `get_rust_info` | — | `{available, version?, error?}` | `version` carries `version`, `rust_edition`, `pyo3_version`, `features` |
| `watch_counter` | — | `AsyncIterator<number>` | streaming procedure — see below |
| `show_notification` | `{message}` | `{success}` | `success` is `false` when there is no tray icon or the tray call raised |
| `close_app` | — | — | destroys the main window |

Two additional methods are part of the protocol but not of the contract: `sub_ready(sub_id)` and
`sub_cancel(sub_id)`.

### A regular call

```mermaid
sequenceDiagram
    autonumber
    participant R as React component
    participant Q as TanStack Query hook
    participant L as PywebviewLink
    participant P as Api (Python)
    participant S as Application service
    participant X as Repository
    R->>Q: mutate / refetch
    Q->>L: client.analyze_text({ text })
    L->>P: api.analyze_text({ text })
    P->>P: validate(AnalyzeTextRequest, payload)
    P->>S: analyze_text(text)
    S->>X: analyze(text)
    X-->>S: TextAnalysis
    S-->>P: TextAnalysisResponse
    P-->>L: model_dump()
    L-->>Q: plain object
    Q-->>R: onSuccess(result)
```

A Python exception rejects the JS promise; the link does not swallow it, so TanStack Query's `onError` runs.

### A streaming call

`watch_counter` returns `{"$orpc": "subscription", "id": "<uuid>"}`. The link recognises the descriptor,
installs a frame handler
and returns an `AsyncIterator`. Nothing is published until the handler is live, and unmounting cancels the
subscription in Python.

```mermaid
sequenceDiagram
    autonumber
    participant C as App.tsx (for await)
    participant L as PywebviewLink
    participant A as Api.watch_counter
    participant B as CounterBroadcaster
    participant H as SubscriptionHub
    participant St as pywebview.state
    C->>L: client.watch_counter(undefined, {signal})
    L->>A: api.watch_counter()
    A->>B: subscribe()
    B->>H: open(topic)
    H-->>A: {"$orpc": "subscription", "id": sub_id}
    A-->>L: descriptor
    L->>L: createFrameSource(sub_id, signal)
    L->>A: api.sub_ready(sub_id)
    A->>H: mark_ready(sub_id)
    Note over B,H: the replay thread was blocked in wait_ready(topic)
    B->>H: publish(topic, current count)
    H->>St: state.orpc_frame = {id, seq, frame: message}
    St-->>L: change event → queue → next()
    L-->>C: yield current count
    Note over C,A: later, the user clicks Increment
    C->>A: api.increment_counter()
    A->>B: broadcast(newCount)
    B->>H: publish(topic, newCount)
    H->>St: state.orpc_frame = {id, seq, frame: message}
    St-->>C: yield newCount
    Note over C,H: unmount → AbortController.abort()
    C->>L: abort
    L->>A: api.sub_cancel(sub_id)
    A->>H: cancel(sub_id)
```

### Frame protocol

Frames travel as a single state assignment,
`window.state.orpc_frame = {"id": <sub_id>, "seq": <int>, "frame": <frame>}`. pywebview JSON-encodes the
value, propagates it to `pywebview.state` in JS and fires a `change` event.

| `frame.event` | Payload | Meaning on the JS side |
| --- | --- | --- |
| `message` | `data: <any>` | one yielded value, pushed onto the iterator queue |
| `error` | `data: <string>` | the iterator throws an `Error` with that message |
| `close` | — | the iterator returns `done` |

The frame kinds are oRPC's async-iterator contract: `message` is the default kind (a `yield`), `error` ends
the stream with a failure (a `throw`), `close` ends it cleanly (a `return`). The order is part of the
protocol, not an implementation detail:

1. **Handshake** — the link installs its frame handler, then calls `sub_ready(sub_id)`. Until then Python
   queues the stream's frames and flushes them in order, so no frame is written to a page that is not
   listening yet.
2. **Data** — one `message` frame per yielded value.
3. **One terminal frame** — `close` when the procedure returned, `error` when it raised. Never both, never
   none, and never a frame after it (`hub.close`/`hub.fail` drop the subscription as they emit it). The JS
   iterator drains its buffered values before it throws, so a stream that failed halfway still delivers what
   it produced.
4. **Cancellation is not a terminal frame** — `sub_cancel` means the consumer went away (iterator
   `return()`, an `AbortSignal`, a closing window). Python stops the producer and sends nothing: there is
   nobody left to receive it.

`seq` is monotonic per subscription, and it is what keeps repeated payloads alive: pywebview skips a state
assignment whose value equals the current one, so two identical frames in a row would otherwise collapse
into one. Values that cannot be JSON-encoded are reported as an `error` frame rather than silently killing
the stream.

### Push-only state

Not every update needs a subscription. `ClockPusher` assigns `window.state.server_time` once per second and
the frontend listens with the domain-neutral helpers in `frontend/src/pywebview-state.ts`:

```mermaid
flowchart LR
    T["ClockPusher thread<br/>every 1.0 s"] -->|"push_state(window, 'server_time', 'HH:MM:SS UTC')"| W["window.state.server_time"]
    W -->|"change event {key, value}"| D["pywebview-state dispatcher"]
    D --> L1["onStateChange('server_time', ...)"]
    W -->|"read once on mount"| L2["readState('server_time')"]
```

State keys in use:

| Key | Writer | Reader |
| --- | --- | --- |
| `orpc_frame` | `SubscriptionHub._broadcast` | `PywebviewLink` (`frameStateKey`) |
| `server_time` | `ClockPusher._loop` | `App.tsx` via `onStateChange` |

### Keeping the two sides in step

1. A procedure exists in `frontend/src/rpc/contract.ts` and as a method on `src/presentation/api.py` with the
   same name.
2. Inputs are validated by the pydantic models in `src/domain/models/requests.py`; the raised `ValueError`
   reaches the JS caller as a rejected promise.
3. Outputs are `model_dump()` of the response models, so the wire keys are `snake_case` and match the Zod
   schemas in the contract.
4. A streaming procedure returns `hub.open(topic=...)` (or is a `@bridge.stream` generator); everything else
   returns a dict.

---

## Reusing the bridge in another project

Nothing in `orpc_bridge/` or `frontend/src/rpc/pywebview-core.ts` mentions this app.

```python
from orpc_bridge import Bridge

bridge = Bridge()

@bridge.procedure
def analyze_text(payload=None):
    return {"words": len(payload["text"].split())}

window = webview.create_window("app", "index.html", js_api=bridge)
bridge.attach_window(window)            # before webview.start()
```

```ts
const link = new PywebviewLink({ readyMethod: "bridge_ready", cancelMethod: "bridge_cancel" });
const client = createORPCClient(link);
```

`orpc_bridge/README.md` documents the protocol and every option (bridge method names, state key,
subscription marker, call timeout, retry, stream start timeout).

---

## Build, run, test

```mermaid
flowchart LR
    Install["task install"] --> Py["uv sync"]
    Install --> Fe["bun install"]
    Py --> Build["task build"]
    Fe --> Build
    Build --> BR["task build:rust<br/>cargo build --release<br/>python copy-build.py"]
    Build --> BF["task build:frontend<br/>tsc -b && vite build → ../dist"]
    BR --> Native["src/hello_core/_native.pyd<br/>or _native.so"]
    BF --> Dist["dist/index.html + assets"]
    Dist --> Run["task dev / task run<br/>uv run main.py"]
    Native --> Run
    Dist --> Exe["task build:exe<br/>build-exe.py → PyInstaller"]
    Native --> Exe
```

| Task | What it does |
| --- | --- |
| `task install` | `uv sync` and `bun install` |
| `task build` | `build:rust` then `build:frontend` |
| `task build:rust` | `cargo build --release`, then `copy-build.py` places the library in `src/hello_core/` as `_native.pyd` (Windows) or `_native.so` (Linux/macOS) |
| `task build:frontend` | `tsc -b && vite build`, output to `dist/` |
| `task dev` | builds everything, then runs with `APP_DEBUG=1` |
| `task run` | `uv run main.py` with debug off |
| `task build:exe` | PyInstaller one-file windowed build |
| `task test` / `task test:rust` | pytest / `cargo test` |
| `task test:frontend` | `node --test` over the transport core (`bun run test`) |
| `task lint` / `task typecheck` | ruff and oxlint / `ty` and `tsc` |
| `task format` | `ruff format`, `cargo fmt`, `oxlint --fix` |
| `task clean` | removes build artifacts, `dist/` and the copied native module |

### Tests

`tests/` runs against the real container, so the suite exercises whichever backend is available:

| File | Covers |
| --- | --- |
| `test_domain_models.py` | pydantic models and enum serialisation |
| `test_services.py` | application services with fake repositories |
| `test_python_repositories.py` | the pure-Python fallback |
| `test_rust_wrapper.py`, `test_rust_repositories.py` | the PyO3 module and its adapters (skipped without it) |
| `test_backend_parity.py` | Rust and Python answers for the same input (skipped without the Rust core) |
| `test_api.py` | the exposed `Api` surface, including the subscription handshake |
| `test_orpc_bridge.py` | the reusable `orpc_bridge` package: queueing before readiness, frame order, terminal frames, cancellation, `Bridge` procedures and streams |
| `test_demo_roundtrip.py` | the demo's own procedures driven over the wire protocol, headless |
| `test_orpc_protocol.py` | `SubscriptionHub`, `wait_ready`/`cancel`, the clock push, input validation |
| `test_container.py` | backend selection and factory wiring |

`frontend/tests/pywebview-core.test.ts` covers the JavaScript transport core (method resolution, retry,
timeouts, frame routing, ordering, cancellation) with `node --test` — no browser needed.

```bash
task test                                   # uv run pytest tests/ -v, then the frontend tests
uv run pytest tests/test_backend_parity.py -q   # only the Rust-vs-Python comparison
cd frontend && bun run test                     # only the transport-core tests
```

Without a built Rust core the suite reports the Rust-specific tests as skipped and everything else must pass.

---

## Packaging a standalone build

```bash
task build:exe
```

`build-exe.py` runs PyInstaller with `--onefile --windowed`, bundles `dist/` next to `main.py`, collects
`webview` and `pythonnet`, and applies `icon.ico`. `sys.stdout` is `None` in a windowed build, so the startup
`print` calls become no-ops; nothing in the app depends on console output.

---

## Troubleshooting

| Symptom | Cause / fix |
| --- | --- |
| `[!] Rust core not found, using pure Python` right after `task build:rust` | The library was not copied under the name Python imports. `copy-build.py` must produce `_native.pyd` on Windows and `_native.so` on Linux/macOS |
| `React frontend not found!` | `dist/index.html` is missing — run `task build:frontend` |
| `pywebview.api has no method "x"` | The contract and the `Api` class disagree on a procedure name |
| A stream never yields | The procedure did not return `hub.open(...)`, or nothing called `wait_ready` / `publish` |
| A stream never ends | Nothing called `hub.close(topic)` or `hub.fail(topic, msg)` |
| First stream frame is missing | The publisher skipped `wait_ready(topic)`; it is the signal that the JS handler exists |
| `task dev` shows a blank window | DevTools are off in `task run`; use `task dev` (or `APP_DEBUG=1`) to inspect it |

---

## Known limitations

- **The demo is a single window.** `close_app` destroys `webview.windows[0]`, and the tray menu assumes the
  same window.
- **The tray icon is best-effort.** `create_tray_icon` catches import and platform errors and continues
  without a tray; `show_notification` then reports `success: false` instead of pretending it worked.
- **`messages_sent` in the Rust state snapshot stays at 0.** Formatting a greeting is pure, so nothing
  increments that field; it is kept in `AppState` so the snapshot shape is stable.
- **`build-exe.py` targets Windows.** It produces a `.exe` and collects `pythonnet`, which pywebview needs for
  the WebView2 backend. `pythonnet` and `clr_loader` are declared for every platform because
  `pyproject.toml` has no platform markers.
- **The JS API is trusted.** Everything exposed through `window.pywebview.api` runs with the app's full
  privileges; this template has no permission layer, and the window loads local files only.
- **`orpc-pywebview.md`** is a longer, project-independent guide to the same protocol. Where it and the code
  differ, the code is authoritative: this app uses `snake_case` wire keys, while the guide shows a
  `model_dump(by_alias=True)` camelCase variant.
- **A stream's terminal frame cannot survive a dead channel.** If the window rejects state writes (the app is
  closing) the subscription is dropped and the JS side sees the stream stop; there is no channel left to
  report it through. A consumer that never confirms readiness is dropped the same way, and the link turns
  that into a clear timeout error instead of an iterator that waits forever.
