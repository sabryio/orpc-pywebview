"""The object you hand to ``webview.create_window(js_api=...)``.

Two ways to expose procedures
-----------------------------
Subclass it — pywebview finds ordinary methods on the class, so this is the
zero-ceremony path:

    class Api(Bridge):
        def analyze_text(self, payload=None):
            return {"words": len(payload["text"].split())}

Register them — useful when the procedures live somewhere else:

    bridge = Bridge()
    bridge.register("analyze_text", analyze_text)

Streaming procedures
--------------------
A generator becomes a real ``AsyncIterator`` in JavaScript. The generator runs
on a daemon thread; its values are published as frames, its completion sends a
``close`` frame, and an exception sends an ``error`` frame with the message:

    @bridge.stream
    def watch_job(payload=None):
        yield {"state": "running"}
        yield {"state": "done"}

The generator starts only after the consumer confirmed readiness, and stops as
soon as the subscription is cancelled.

Exposed surface
---------------
Everything pywebview can see becomes a JavaScript method, so the plumbing
(``register``, ``attach_window``, ``push``, ...) is marked ``_serializable =
False`` — pywebview's own opt-out — and stays Python-side. What is left is the
procedures plus ``sub_ready`` / ``sub_cancel``, which the link calls.
"""

from __future__ import annotations

import logging
import threading
import types
import uuid
from collections.abc import Callable, Iterator
from typing import Any, Final, TypeVar

from .hub import SubscriptionHub
from .protocol import SUB_ID_KEY, unserialisable_reason

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=Callable[..., Any])

#: Names the protocol owns. Registering a procedure under one of them would
#: replace the handler the link calls, so it is refused at registration time.
RESERVED_NAMES: Final[frozenset[str]] = frozenset(
    {
        "attach_window",
        "hub",
        "names",
        "procedure",
        "push",
        "register",
        "stream",
        "sub_cancel",
        "sub_ready",
    }
)


def _python_only(fn: F) -> F:
    """Marks a method as Python-side: pywebview will not expose it to JS."""
    fn._serializable = False  # type: ignore[attr-defined]
    return fn


class Bridge:
    """Registry plus protocol handlers for oRPC-over-pywebview procedures."""

    def __init__(self, hub: SubscriptionHub | None = None) -> None:
        self.hub = hub if hub is not None else SubscriptionHub()
        self._procedures: dict[str, Callable[[Any], Any]] = {}

    # ── window ────────────────────────────────────────────────────────────────

    @_python_only
    def attach_window(self, window: Any) -> None:
        """Starts pushing frames to the window. Call after create_window()."""
        self.hub.attach(window)

    @_python_only
    def push(self, key: str, value: Any) -> bool:
        """Writes a non-RPC value to the window's shared state."""
        return self.hub.push(key, value)

    # ── registration ──────────────────────────────────────────────────────────

    @_python_only
    def register(self, name: str, fn: Callable[[Any], Any]) -> None:
        """Exposes ``fn`` as the procedure ``name``.

        ``fn`` receives the procedure input (a dict, or None for a procedure
        called without input) and returns a JSON-serialisable value.

        Raises:
            ValueError: the name is empty, starts with an underscore (pywebview
                never exposes such a method, so the call would fail in the page
                instead of here), or is one the protocol owns.
            TypeError: ``fn`` is not callable.
        """
        if not isinstance(name, str) or not name.strip():
            raise ValueError("procedure name must be a non-empty string")
        if name.startswith("_"):
            raise ValueError(
                f"procedure name {name!r} starts with an underscore: pywebview never "
                "exposes such methods, so the procedure could never be called."
            )
        if name in RESERVED_NAMES:
            raise ValueError(f"procedure name {name!r} is reserved by the bridge protocol.")
        if not callable(fn):
            raise TypeError(f"procedure {name!r} must be callable, got {type(fn).__name__}")
        setattr(self, name, self._bind(name, fn))
        self._procedures[name] = fn

    @_python_only
    def procedure(self, fn: F | None = None, *, name: str | None = None) -> Any:
        """Decorator form of :meth:`register`."""

        def decorate(target: F) -> F:
            self.register(name or target.__name__, target)
            return target

        return decorate(fn) if fn is not None else decorate

    @_python_only
    def stream(self, fn: F | None = None, *, name: str | None = None) -> Any:
        """Decorator: exposes a generator function as a streaming procedure."""

        def decorate(target: F) -> F:
            self.register(name or target.__name__, self._stream_adapter(target))
            return target

        return decorate(fn) if fn is not None else decorate

    @_python_only
    def names(self) -> list[str]:
        """Names of the procedures registered through register/procedure/stream."""
        return sorted(self._procedures)

    # ── protocol handlers (called by the JS link) ─────────────────────────────

    def sub_ready(self, sub_id: str) -> dict:
        """Called by the link once its frame handler is installed."""
        return self.hub.mark_ready(sub_id)

    def sub_cancel(self, sub_id: str) -> dict:
        """Called by the link when the iterator is closed or aborted."""
        return self.hub.cancel(sub_id)

    # ── internals ─────────────────────────────────────────────────────────────

    def _bind(self, name: str, fn: Callable[[Any], Any]) -> types.MethodType:
        """Builds a bound method so pywebview reports the right parameters.

        pywebview reads the signature of every exposed callable and drops its
        first argument (assumed to be ``self``); a plain function assigned to
        the instance would be reported with the wrong parameter list.
        """

        def call(_self: Any, payload: Any = None) -> Any:
            try:
                result = fn(payload)
            except Exception:
                # pywebview reports these to the page as a rejected promise
                # carrying the exception's type and message; passing them
                # through untouched keeps that contract.
                raise
            except BaseException as exc:
                # pywebview's bridge only catches Exception: a SystemExit or
                # KeyboardInterrupt raised here would kill the worker thread
                # before it answers, and the caller's promise would never
                # settle. Report it as an ordinary failure instead.
                logger.exception("Procedure %r raised %s", name, type(exc).__name__)
                raise RuntimeError(f"{type(exc).__name__}: {exc}") from exc

            # pywebview encodes the result with json.dumps and the page decodes
            # it with JSON.parse. A value the page cannot parse (NaN, Infinity,
            # bytes, a datetime, a set, a cycle) would leave the call hanging
            # with no answer, because the callback that settles the promise is
            # consumed before the parse happens. Fail loudly here instead.
            reason = unserialisable_reason(result)
            if reason is not None:
                raise TypeError(
                    f"procedure {name!r} returned a value the page cannot decode: {reason}"
                )
            return result

        call.__name__ = name
        return types.MethodType(call, self)

    def _stream_adapter(self, gen_fn: Callable[[Any], Iterator[Any]]) -> Callable[[Any], Any]:
        def open_stream(payload: Any = None) -> dict[str, Any]:
            topic = str(uuid.uuid4())
            descriptor = self.hub.open(topic=topic)
            sub_id = descriptor[SUB_ID_KEY]
            threading.Thread(
                target=self._pump,
                args=(sub_id, topic, gen_fn, payload),
                name=f"orpc-stream-{topic[:8]}",
                daemon=True,
            ).start()
            return descriptor

        return open_stream

    def _pump(
        self,
        sub_id: str,
        topic: str,
        gen_fn: Callable[[Any], Iterator[Any]],
        payload: Any,
    ) -> None:
        """Drains one generator into frames until it ends, fails or is cancelled.

        Exactly one of three things happens: the generator is exhausted and a
        ``close`` frame ends the stream, it raises and an ``error`` frame ends
        it, or the consumer cancelled and nothing is sent (there is nobody left
        to receive it). The generator's ``finally`` blocks always run, on this
        thread, before the subscription is dropped.
        """
        if not self.hub.wait_ready(topic):
            # The consumer never confirmed readiness (page reload, wrong method
            # name, an abandoned iterator): drop the subscription so it does not
            # linger, and never run the generator.
            self.hub.cancel(sub_id)
            return

        generator: Any = None
        try:
            generator = gen_fn(payload)
            for item in generator:
                if not self.hub.is_active(sub_id):
                    return  # cancelled: no terminal frame, nobody to send it to
                self.hub.publish(topic, item)
        except Exception as exc:
            logger.exception("Streaming procedure failed: %s", topic)
            self.hub.fail(topic, str(exc) or type(exc).__name__)
        except BaseException as exc:
            # KeyboardInterrupt/SystemExit would kill this thread without a
            # terminal frame, leaving the consumer waiting forever for a stream
            # the hub still believes is open.
            logger.exception("Streaming procedure aborted: %s", topic)
            self.hub.fail(topic, f"{type(exc).__name__}: {exc}".rstrip(": "))
        else:
            self.hub.close(topic)
        finally:
            # Deterministic cleanup: the consumer may already be gone, and the
            # generator's `finally` blocks must still run on this thread rather
            # than whenever the interpreter happens to collect it.
            close = getattr(generator, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    logger.exception("Streaming procedure failed while closing: %s", topic)
