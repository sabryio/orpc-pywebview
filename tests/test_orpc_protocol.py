"""Tests for the reusable oRPC protocol hub and request validation."""

from __future__ import annotations

from typing import cast

import pytest

from orpc_bridge import SUB_DESCRIPTOR, SUB_ID_KEY, Envelope, SubscriptionHub, push_state
from src.domain.models.requests import (
    AnalyzeTextRequest,
    FibonacciRequest,
    StatsRequest,
    validate,
)
from src.presentation.event_push import SERVER_TIME_KEY, ClockPusher


class RecordingState:
    """Stands in for the pywebview window: records state assignments."""

    class _State:
        assignments: list[tuple[str, object]]

        def __init__(self) -> None:
            self.assignments = []

        def __setattr__(self, key: str, value: object) -> None:
            if key != "assignments":
                self.assignments.append((key, value))
            object.__setattr__(self, key, value)

    class Window:
        def __init__(self) -> None:
            self.state = RecordingState._State()


@pytest.fixture
def window() -> RecordingState.Window:
    return RecordingState.Window()


@pytest.fixture
def hub(window: RecordingState.Window) -> SubscriptionHub:
    hub = SubscriptionHub()
    hub.attach(window)
    return hub


def test_open_returns_descriptor_and_tracks_topic(hub: SubscriptionHub) -> None:
    descriptor = hub.open(topic="count-1")
    assert descriptor == {SUB_DESCRIPTOR: "subscription", SUB_ID_KEY: descriptor[SUB_ID_KEY]}
    assert hub.topics() == ["count-1"]
    hub.cancel(descriptor[SUB_ID_KEY])
    assert hub.topics() == []


def test_publish_writes_frame_envelope_for_topic(
    hub: SubscriptionHub, window: RecordingState.Window
) -> None:
    descriptor = hub.open(topic="count-2")
    # Frames are held until the link confirms its handler is installed.
    hub.mark_ready(descriptor[SUB_ID_KEY])
    hub.publish("count-2", {"kind": "tick", "value": 1, "total": 3})

    state = window.state.assignments
    assert len(state) == 1
    key, recorded = state[0]
    envelope = cast("Envelope", recorded)
    assert key == "orpc_frame"
    assert envelope["id"] == descriptor[SUB_ID_KEY]
    assert envelope["seq"] == 1
    assert envelope["frame"] == {
        "event": "message",
        "data": {"kind": "tick", "value": 1, "total": 3},
    }


def test_close_drops_subscription_after_final_frame(hub: SubscriptionHub) -> None:
    descriptor = hub.open(topic="count-3")
    hub.close("count-3")
    assert hub.topics() == []
    assert hub.cancel(descriptor[SUB_ID_KEY]) == {"cancelled": True}


def test_push_state_records_assignment(window: RecordingState.Window) -> None:
    push_state(window, "counter", 3)
    assert window.state.assignments == [("counter", 3)]


def test_push_state_without_window_is_noop() -> None:
    push_state(None, "counter", 3)  # must not raise


def test_wait_ready_blocks_until_mark_ready(hub: SubscriptionHub) -> None:
    descriptor = hub.open(topic="count-ready")
    # Nothing has confirmed readiness yet — a short timeout must give up.
    assert hub.wait_ready("count-ready", timeout=0.05) is False

    hub.mark_ready(descriptor[SUB_ID_KEY])
    assert hub.wait_ready("count-ready", timeout=0.05) is True


def test_wait_ready_returns_false_after_cancel(hub: SubscriptionHub) -> None:
    descriptor = hub.open(topic="count-cancel")
    hub.cancel(descriptor[SUB_ID_KEY])
    assert hub.wait_ready("count-cancel", timeout=0.05) is False


def test_validate_surfaces_field_errors_as_value_error() -> None:
    with pytest.raises(ValueError, match="n"):
        validate(FibonacciRequest, {"n": -1})
    with pytest.raises(ValueError, match="numbers"):
        validate(StatsRequest, {})


def test_request_models_dump_procedure_inputs() -> None:
    assert AnalyzeTextRequest(text="hello world").model_dump() == {"text": "hello world"}
    assert StatsRequest(numbers=[1.0, 2.0]).model_dump() == {"numbers": [1.0, 2.0]}


def test_clock_pusher_writes_server_time_state(
    hub: SubscriptionHub, window: RecordingState.Window
) -> None:
    import re
    import time as _time

    pusher = ClockPusher(hub)
    pusher.start()
    try:
        deadline = _time.monotonic() + 3.0
        while _time.monotonic() < deadline and not window.state.assignments:
            _time.sleep(0.05)
    finally:
        pusher.stop()

    pushed = dict(window.state.assignments)
    assert SERVER_TIME_KEY in pushed
    assert re.fullmatch(r"\d{2}:\d{2}:\d{2} UTC", str(pushed[SERVER_TIME_KEY]))
