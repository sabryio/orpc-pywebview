"""Subscription hub: tracks streams and pushes their frames to the window.

The hub is application-agnostic. A subscription is bound to a *topic* — an
opaque string the caller chooses — and frames published to a topic reach every
subscription watching it.

Delivery rules
--------------
* A frame for a subscription that has not confirmed readiness yet is queued,
  not written to the window: the JavaScript consumer installs its frame
  handler only after the procedure call returns, so anything written earlier
  is written to nobody. Queued frames are flushed in order when readiness
  arrives (``mark_ready``) or when the window is attached (``attach``).
* The queue is bounded (``max_pending``). A consumer that never shows up
  cannot grow the hub's memory without limit; the subscription is dropped with
  a warning instead.
* A frame that the window refuses (the window is gone) drops its subscription.
  Keeping it would leave a worker publishing forever into a dead window.
* Terminal frames (``close``/``fail``) are delivered best-effort and drop the
  subscription immediately, so ``topics()`` never reports a dead stream.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Final

from .protocol import (
    FRAME_STATE_KEY,
    envelope,
    frame_close,
    frame_error,
    frame_message,
    subscription_descriptor,
)

logger = logging.getLogger(__name__)

#: Default seconds ``wait_ready`` blocks before giving up.
DEFAULT_READY_TIMEOUT: Final = 10.0

#: Default number of frames held for a subscription that is not ready yet.
DEFAULT_MAX_PENDING: Final = 1024


def push_state(window: Any, key: str, value: Any) -> bool:
    """Assigns a top-level property on the window's shared state object.

    pywebview serialises the value and delivers it to ``pywebview.state`` in
    JavaScript, firing its ``change`` event. Safe to call from any thread.

    Returns:
        True when the assignment reached pywebview, False when there is no
        window or the assignment failed. Failures are logged, never raised.
    """
    if window is None:
        return False
    try:
        setattr(window.state, key, value)
    except Exception:
        logger.warning("Failed to set window.state.%s", key, exc_info=True)
        return False
    return True


@dataclass
class _Subscription:
    """One open stream, keyed by its subscription id."""

    sub_id: str
    topic: str
    ready: threading.Event = field(default_factory=threading.Event)
    seq: int = 0
    pending: list[dict[str, Any]] = field(default_factory=list)
    #: A terminal frame is queued but the consumer has not confirmed readiness
    #: yet, so the subscription is only waiting to be flushed.
    closing: bool = False


class SubscriptionHub:
    """Tracks active stream subscriptions and pushes their frames.

    A hub may be used from any thread; the registry and the per-subscription
    queues are guarded by a lock. State writes happen outside the lock so a
    slow window never blocks a worker that is opening or closing a stream.

    ``_serializable = False`` keeps pywebview from walking into the hub when it
    enumerates the exposed API object — the hub is an internal collaborator,
    not part of the JS surface.
    """

    _serializable = False

    def __init__(
        self,
        window: Any = None,
        *,
        ready_timeout: float = DEFAULT_READY_TIMEOUT,
        max_pending: int = DEFAULT_MAX_PENDING,
    ) -> None:
        self._window = window
        self._ready_timeout = ready_timeout
        self._max_pending = max_pending
        self._lock = threading.Lock()
        self._subs: dict[str, _Subscription] = {}

    # ── window ────────────────────────────────────────────────────────────────

    @property
    def window(self) -> Any:
        """The window the hub currently pushes to (may be None)."""
        return self._window

    def attach(self, window: Any) -> None:
        """Sets or replaces the window the hub pushes to.

        Frames queued for already-ready subscriptions are flushed to the new
        window, so a hub created before the window existed still delivers.
        """
        with self._lock:
            self._window = window
            flush = [
                (sub, sub.pending)
                for sub in self._subs.values()
                if sub.ready.is_set() and sub.pending
            ]
            for sub, _ in flush:
                sub.pending = []
        for sub, pending in flush:
            self._deliver_all(sub.sub_id, pending)

    # ── lifecycle ─────────────────────────────────────────────────────────────

    def open(self, topic: str) -> dict[str, Any]:
        """Opens a subscription on a topic and returns the link descriptor.

        Return this dict directly from a streaming procedure:

            def watch_job(self, payload=None):
                return self.hub.open(topic=payload["jobId"])
        """
        sub_id = str(uuid.uuid4())
        with self._lock:
            self._subs[sub_id] = _Subscription(sub_id=sub_id, topic=topic)
        return subscription_descriptor(sub_id)

    def mark_ready(self, sub_id: str) -> dict[str, Any]:
        """Marks a subscription ready and flushes its queued frames.

        The link calls this once its frame handler is installed. An unknown or
        already-dropped subscription is reported as not ready: acknowledging it
        would leave the JavaScript iterator waiting for frames nobody will send.
        """
        with self._lock:
            sub = self._subs.get(sub_id)
            if sub is None:
                return {"ready": False, "reason": "unknown-subscription"}
            sub.ready.set()
            pending = sub.pending
            sub.pending = []
            window = self._window
            if window is not None and sub.closing:
                # Its terminal frame is in `pending`: flush it, then forget it.
                self._subs.pop(sub_id, None)

        if window is None:
            # No window to flush into yet; keep the frames for attach().
            with self._lock:
                sub = self._subs.get(sub_id)
                if sub is not None:
                    sub.pending = pending + sub.pending
            return {"ready": True}

        if not self._deliver_all(sub_id, pending):
            return {"ready": False, "reason": "window-unavailable"}
        return {"ready": True}

    def wait_ready(self, topic: str, timeout: float | None = None) -> bool:
        """Blocks until at least one subscription of the topic is ready.

        Workers call this before their first publish so nothing is produced
        while the consumer is still being set up. Frames published in the
        meantime are queued per subscription, so a second subscriber that
        becomes ready later still receives them.

        Returns:
            True when a subscriber signalled readiness, False when the topic
            has no subscription left (cancelled or closed) or the timeout
            elapsed first.
        """
        limit = self._ready_timeout if timeout is None else timeout
        deadline = time.monotonic() + limit
        while True:
            with self._lock:
                subs = [
                    sub for sub in self._subs.values() if sub.topic == topic and not sub.closing
                ]
                if not subs:
                    return False
                if any(sub.ready.is_set() for sub in subs):
                    return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.02)

    def cancel(self, sub_id: str) -> dict[str, Any]:
        """Drops one subscription. Expose as ``sub_cancel`` for the link.

        Releases any ``wait_ready`` waiter for the topic, so a cancelled stream
        stops its worker instead of publishing into nothing.
        """
        with self._lock:
            sub = self._subs.pop(sub_id, None)
        if sub is not None:
            sub.ready.set()
        return {"cancelled": True}

    def is_active(self, sub_id: str) -> bool:
        """True while the subscription is still open and not already finishing."""
        with self._lock:
            sub = self._subs.get(sub_id)
            return sub is not None and not sub.closing

    def pending_frames(self, sub_id: str) -> int:
        """Number of frames queued for a subscription that is not ready yet."""
        with self._lock:
            sub = self._subs.get(sub_id)
            return 0 if sub is None else len(sub.pending)

    def topics(self) -> list[str]:
        """Returns the topics that currently have at least one open subscriber."""
        with self._lock:
            return sorted({sub.topic for sub in self._subs.values() if not sub.closing})

    # ── frame publishing ──────────────────────────────────────────────────────

    def publish(self, topic: str, data: Any) -> None:
        """Pushes a "message" frame to every subscription watching the topic.

        The value must survive JSON encoding — pywebview serialises every state
        write, and a value it cannot encode would kill the stream without a
        trace. Such a value is reported to the consumer as an error frame
        instead, so a broken payload never looks like a silent stall.
        """
        try:
            json.dumps(data)
        except (TypeError, ValueError) as exc:
            self.fail(topic, f"stream value is not JSON-serialisable: {exc}")
            return
        self._broadcast(topic, frame_message(data))

    def fail(self, topic: str, message: str) -> None:
        """Pushes an "error" frame to the topic's subscriptions and drops them."""
        self._broadcast(topic, frame_error(message), final=True)

    def close(self, topic: str) -> None:
        """Pushes a "close" frame to the topic's subscriptions and drops them."""
        self._broadcast(topic, frame_close(), final=True)

    def push(self, key: str, value: Any) -> bool:
        """Writes any top-level state key (non-RPC push). See push_state()."""
        return push_state(self._window, key, value)

    # ── internals ─────────────────────────────────────────────────────────────

    def _broadcast(self, topic: str, frame: dict[str, Any], final: bool = False) -> None:
        """Pushes a frame to the topic's subscriptions.

        ``final`` marks a terminal frame (close/error). oRPC's contract is one
        terminal frame per stream, after every data frame: a subscription that
        has not confirmed readiness yet gets the terminal frame *queued behind*
        its pending data, and is dropped once ``mark_ready`` flushes the lot.
        Nothing is ever written after it, because the subscription is gone.
        """
        with self._lock:
            targets = [sub for sub in self._subs.values() if sub.topic == topic]
            window = self._window
            send: list[tuple[str, dict[str, Any]]] = []

            for sub in targets:
                if final and sub.closing:
                    continue  # a terminal frame is already queued for this stream
                sub.seq += 1
                env = envelope(sub.sub_id, sub.seq, frame)
                if final and (sub.ready.is_set() or window is None):
                    self._subs.pop(sub.sub_id, None)
                    sub.ready.set()
                    if window is not None:
                        send.append((sub.sub_id, env))
                elif final:
                    sub.closing = True
                    sub.pending.append(env)
                elif sub.ready.is_set() and window is not None:
                    send.append((sub.sub_id, env))
                elif len(sub.pending) >= self._max_pending:
                    self._subs.pop(sub.sub_id, None)
                    sub.ready.set()
                    logger.warning(
                        "Dropping subscription %s: %d frames queued before the consumer"
                        " confirmed readiness",
                        sub.sub_id,
                        self._max_pending,
                    )
                else:
                    sub.pending.append(env)

        for sub_id, env in send:
            if not push_state(window, FRAME_STATE_KEY, env) and not final:
                self._drop_undeliverable(sub_id)

    def _deliver_all(self, sub_id: str, envelopes: list[dict[str, Any]]) -> bool:
        """Pushes queued envelopes in order; drops the subscription on failure."""
        window = self._window
        for env in envelopes:
            if not push_state(window, FRAME_STATE_KEY, env):
                self._drop_undeliverable(sub_id)
                return False
        return True

    def _drop_undeliverable(self, sub_id: str) -> None:
        with self._lock:
            sub = self._subs.pop(sub_id, None)
        if sub is not None:
            sub.ready.set()
            logger.warning(
                "Dropping subscription %s on topic %r: the window rejected a state write",
                sub_id,
                sub.topic,
            )
