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
from typing import Any, TypeVar

from .hub import SubscriptionHub
from .protocol import SUB_ID_KEY

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=Callable[..., Any])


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
        """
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
            return fn(payload)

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
        """Drains one generator into frames until it ends, fails or is cancelled."""
        if not self.hub.wait_ready(topic):
            # The consumer never confirmed readiness (page reload, wrong method
            # name, an abandoned iterator): drop the subscription so it does not
            # linger, and never run the generator.
            self.hub.cancel(sub_id)
            return
        try:
            for item in gen_fn(payload):
                if not self.hub.is_active(sub_id):
                    return
                self.hub.publish(topic, item)
        except Exception as exc:
            logger.exception("Streaming procedure failed: %s", topic)
            self.hub.fail(topic, str(exc) or type(exc).__name__)
        else:
            self.hub.close(topic)
