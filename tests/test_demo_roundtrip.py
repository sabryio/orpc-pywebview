"""End-to-end check of the demo's own procedures over the bridge protocol.

This drives the real `Api` object exactly the way `frontend/src/rpc/link.ts`
does — call a procedure, confirm readiness, read the frame envelopes the link
routes by subscription id, cancel — without a GUI. It is the headless
equivalent of clicking through the demo window.
"""

from __future__ import annotations

import time
from typing import Any

import pytest

from orpc_bridge import FRAME_STATE_KEY, SUB_ID_KEY
from src.infrastructure.container import DependencyContainer
from src.presentation import Api


class LinkWindow:
    """A pywebview window stand-in that keeps the state assignments."""

    class _State:
        def __init__(self) -> None:
            self.assignments: list[tuple[str, Any]] = []

        def __setattr__(self, key: str, value: Any) -> None:
            if key != "assignments":
                self.assignments.append((key, value))
            object.__setattr__(self, key, value)

    def __init__(self) -> None:
        self.state = LinkWindow._State()

    def frames(self, sub_id: str) -> list[dict[str, Any]]:
        return [
            envelope["frame"]
            for key, envelope in self.state.assignments
            if key == FRAME_STATE_KEY and envelope["id"] == sub_id
        ]


def wait_for(predicate, timeout: float = 2.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


@pytest.fixture
def demo():
    api = Api(DependencyContainer())
    window = LinkWindow()
    api.attach_window(window)
    try:
        yield api, window
    finally:
        api._clock.stop()


def test_regular_procedures_return_the_contract_shapes(demo) -> None:
    api, _ = demo

    message = api.get_message()
    assert set(message) >= {"message", "timestamp", "backend", "count"}

    analysis = api.analyze_text({"text": "hello world"})
    assert analysis["analysis"]["words"] == 2

    fib = api.calculate_fibonacci({"n": 10})
    assert fib["result"] == 55

    assert api.get_system_info()["arch"]
    assert api.get_rust_info()["available"] in (True, False)


def test_invalid_input_raises_so_the_promise_rejects(demo) -> None:
    api, _ = demo
    with pytest.raises(ValueError):
        api.calculate_fibonacci({"n": -1})


def test_counter_stream_replays_then_broadcasts(demo) -> None:
    api, window = demo

    start = api.get_message()["count"]
    descriptor = api.watch_counter()
    sub_id = descriptor[SUB_ID_KEY]
    assert api.sub_ready(sub_id) == {"ready": True}

    assert wait_for(lambda: window.frames(sub_id) == [{"event": "message", "data": start}])

    incremented = api.increment_counter()
    assert wait_for(
        lambda: window.frames(sub_id)[-1] == {"event": "message", "data": incremented["count"]}
    )


def test_cancelled_stream_stops_receiving_frames(demo) -> None:
    api, window = demo

    descriptor = api.watch_counter()
    sub_id = descriptor[SUB_ID_KEY]
    api.sub_ready(sub_id)
    assert wait_for(lambda: window.frames(sub_id) != [])

    assert api.sub_cancel(sub_id) == {"cancelled": True}
    before = len(window.frames(sub_id))
    api.increment_counter()
    time.sleep(0.1)

    assert len(window.frames(sub_id)) == before


def test_server_time_keeps_pushing_on_its_state_key(demo) -> None:
    _, window = demo
    assert wait_for(
        lambda: any(key == "server_time" for key, _ in window.state.assignments), timeout=3.0
    )


def test_unknown_subscription_is_not_acknowledged(demo) -> None:
    api, _ = demo
    assert api.sub_ready("stale-id") == {"ready": False, "reason": "unknown-subscription"}
