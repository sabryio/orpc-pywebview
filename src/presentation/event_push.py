"""Event push layer: maps application events to the oRPC wire protocol.

This module is the single place that knows how domain events map to outgoing
subscription frames. api.py calls these helpers; it never calls hub.publish
or push directly.

Separating concerns:
  api.py         — receives JS calls, validates inputs, coordinates work
  event_push.py  — decides what goes on the wire and how it is serialised
  orpc_bridge    — knows nothing about the app; just pushes frames
"""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from orpc_bridge import Descriptor, SubscriptionHub

logger = logging.getLogger(__name__)

# ─── State key registry ───────────────────────────────────────────────────────

#: State key for the server-time push. JS subscribes with onStateChange().
SERVER_TIME_KEY = "server_time"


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

    def subscribe(self) -> Descriptor:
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


# ─── Server time push ────────────────────────────────────────────────────────


class ClockPusher:
    """Pushes the current UTC time to window.state.server_time every second.

    Non-RPC push: no subscription, no iterator — just a raw state assignment
    via the hub. The React app subscribes with onStateChange(SERVER_TIME_KEY).
    """

    def __init__(self, hub: SubscriptionHub) -> None:
        self._hub = hub
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Start the background clock thread. Call after the window is attached.

        Idempotent: a second call stops the previous thread first, so repeated
        attach_window() calls cannot leave two clocks pushing to two windows.
        """
        self.stop()
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="orpc-clock", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop the clock thread gracefully."""
        self._stop.set()
        thread, self._thread = self._thread, None
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)

    def _loop(self) -> None:
        while not self._stop.wait(1.0):
            self._hub.push(SERVER_TIME_KEY, datetime.now(UTC).strftime("%H:%M:%S UTC"))
