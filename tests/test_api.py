"""Tests for the API controller (presentation layer)."""

from typing import cast
from unittest.mock import MagicMock, patch

import pytest

from orpc_bridge import SUB_DESCRIPTOR, SUB_ID_KEY, Frame, SubscriptionHub
from src.infrastructure.container import DependencyContainer
from src.presentation import Api
from src.presentation.api import TrayIcon
from tests.conftest import RUST_AVAILABLE


def nested(payload: dict[str, object], key: str) -> dict[str, object]:
    """Reads a nested JSON object out of a procedure result."""
    return cast("dict[str, object]", payload[key])


def number(payload: dict[str, object], key: str) -> int:
    """Reads an integer out of a procedure result, failing the test if it is not one."""
    value = payload[key]
    assert isinstance(value, int), f"{key} is {type(value).__name__}, not int"
    return value


def figure(payload: dict[str, object], key: str) -> float:
    """Reads a number out of a procedure result, failing the test if it is not one."""
    value = payload[key]
    assert isinstance(value, int | float), f"{key} is {type(value).__name__}, not a number"
    return float(value)


class FakeWindow:
    """Stands in for a pywebview window and records every state assignment."""

    class State:
        """The state proxy: pywebview notices a write by attribute assignment."""

        def __init__(self) -> None:
            self.assignments: list[tuple[str, object]] = []

        def __setattr__(self, key: str, value: object) -> None:
            if key != "assignments":
                self.assignments.append((key, value))
            object.__setattr__(self, key, value)

    def __init__(self) -> None:
        self.state = FakeWindow.State()

    def destroy(self) -> None:
        """Nothing to tear down in a headless test."""


def fake_tray() -> MagicMock:
    """A tray icon that records what the API asked it to show."""
    return MagicMock()


@pytest.fixture
def container() -> DependencyContainer:
    """Real container — uses Rust if available, Python otherwise."""
    return DependencyContainer()


@pytest.fixture
def api(container: DependencyContainer) -> Api:
    """Api instance wired to the real container and a subscription hub."""
    return Api(container, SubscriptionHub())


# ---------------------------------------------------------------------------
# Message endpoint
# ---------------------------------------------------------------------------


class TestApiGetMessage:
    def test_returns_dict_with_required_keys(self, api: Api) -> None:
        result = api.get_message()
        assert isinstance(result, dict)
        assert "message" in result
        assert "timestamp" in result
        assert "backend" in result
        assert "count" in result

    def test_message_contains_greeting(self, api: Api) -> None:
        result = api.get_message()
        assert "Hello" in str(result["message"])

    def test_count_is_stable_across_calls(self, api: Api) -> None:
        r1 = api.get_message()
        r2 = api.get_message()
        assert r2["count"] == r1["count"]

    def test_backend_value(self, api: Api) -> None:
        result = api.get_message()
        expected = "Rust 🦀" if RUST_AVAILABLE else "Python 🐍"
        assert result["backend"] == expected


# ---------------------------------------------------------------------------
# Counter increment endpoint
# ---------------------------------------------------------------------------


class TestApiIncrementCounter:
    def test_returns_count_state_and_backend(self, api: Api) -> None:
        result = api.increment_counter()
        assert isinstance(result, dict)
        assert isinstance(result["count"], int)
        assert "state" in result
        expected = "Rust 🦀" if RUST_AVAILABLE else "Python 🐍"
        assert result["backend"] == expected

    def test_count_increments(self, api: Api) -> None:
        r1 = api.increment_counter()
        r2 = api.increment_counter()
        assert number(r2, "count") == number(r1, "count") + 1

    def test_get_message_reports_incremented_count(self, api: Api) -> None:
        incremented = api.increment_counter()
        message = api.get_message()
        assert number(message, "count") == number(incremented, "count")

    def test_state_snapshot_reflects_increment(self, api: Api) -> None:
        if not RUST_AVAILABLE:
            pytest.skip("Rust state snapshot requires the Rust core")
        before = api.increment_counter()
        after = api.increment_counter()
        assert (
            number(nested(after, "state"), "counter")
            == number(after, "count")
            == number(before, "count") + 1
        )

    def test_get_message_leaves_the_state_snapshot_untouched(self, api: Api) -> None:
        """get_message is documented as read-only, so repeated greetings must
        not change the state the UI displays."""
        if not RUST_AVAILABLE:
            pytest.skip("Rust state snapshot requires the Rust core")
        api.increment_counter()
        first = api.get_message()["state"]
        second = api.get_message()["state"]
        assert second == first


# ---------------------------------------------------------------------------
# Text analysis endpoint
# ---------------------------------------------------------------------------


class TestApiAnalyzeText:
    def test_returns_dict_with_analysis(self, api: Api) -> None:
        result = api.analyze_text({"text": "hello world"})
        assert isinstance(result, dict)
        assert "analysis" in result
        assert "backend" in result

    def test_analysis_fields(self, api: Api) -> None:
        result = api.analyze_text({"text": "hello world"})
        analysis = nested(result, "analysis")
        assert analysis["characters"] == 11
        assert analysis["words"] == 2

    def test_empty_text(self, api: Api) -> None:
        result = api.analyze_text({"text": ""})
        analysis = nested(result, "analysis")
        assert analysis["words"] == 0
        assert analysis["characters"] == 0
        assert analysis["lines"] == 1

    def test_counts_characters_not_bytes(self, api: Api) -> None:
        result = api.analyze_text({"text": "مرحبا"})
        analysis = nested(result, "analysis")
        assert analysis["characters"] == 5
        assert analysis["words"] == 1

    def test_missing_text_raises_value_error(self, api: Api) -> None:
        with pytest.raises(ValueError, match="text"):
            api.analyze_text({})


# ---------------------------------------------------------------------------
# Fibonacci endpoint
# ---------------------------------------------------------------------------


class TestApiCalculateFibonacci:
    @pytest.mark.parametrize("n,expected", [(0, 0), (1, 1), (10, 55), (20, 6765)])
    def test_fibonacci(self, api: Api, n: int, expected: int) -> None:
        result = api.calculate_fibonacci({"n": n})
        assert result["result"] == expected
        assert figure(result, "time_ms") >= 0
        assert "backend" in result

    def test_fibonacci_too_large_raises(self, api: Api) -> None:
        with pytest.raises(ValueError, match="too large"):
            api.calculate_fibonacci({"n": 94})

    def test_negative_n_raises_value_error(self, api: Api) -> None:
        with pytest.raises(ValueError, match="n"):
            api.calculate_fibonacci({"n": -1})


# ---------------------------------------------------------------------------
# Statistics endpoint
# ---------------------------------------------------------------------------


class TestApiCalculateStats:
    def test_normal(self, api: Api) -> None:
        result = api.calculate_stats({"numbers": [1.0, 2.0, 3.0, 4.0, 5.0]})
        stats = nested(result, "stats")
        assert stats["count"] == 5
        assert stats["mean"] == pytest.approx(3.0)
        assert "backend" in result

    def test_single_element(self, api: Api) -> None:
        result = api.calculate_stats({"numbers": [42.0]})
        stats = nested(result, "stats")
        assert stats["count"] == 1
        assert stats["stdev"] == 0

    def test_empty_raises(self, api: Api) -> None:
        if RUST_AVAILABLE:
            with pytest.raises(ValueError, match="Empty list"):
                api.calculate_stats({"numbers": []})
        else:
            import statistics

            with pytest.raises(statistics.StatisticsError):
                api.calculate_stats({"numbers": []})

    def test_missing_numbers_raises_value_error(self, api: Api) -> None:
        with pytest.raises(ValueError, match="numbers"):
            api.calculate_stats({})


# ---------------------------------------------------------------------------
# System info endpoint
# ---------------------------------------------------------------------------


class TestApiGetSystemInfo:
    def test_returns_dict(self, api: Api) -> None:
        result = api.get_system_info()
        assert isinstance(result, dict)
        assert "os" in result
        assert "arch" in result

    def test_os_is_nonempty(self, api: Api) -> None:
        result = api.get_system_info()
        assert result["os"] != ""


# ---------------------------------------------------------------------------
# Rust info endpoint
# ---------------------------------------------------------------------------


class TestApiGetRustInfo:
    def test_returns_dict(self, api: Api) -> None:
        result = api.get_rust_info()
        assert isinstance(result, dict)
        assert "available" in result
        assert isinstance(result["available"], bool)

    def test_available_matches_rust_status(self, api: Api) -> None:
        result = api.get_rust_info()
        assert result["available"] == RUST_AVAILABLE


# ---------------------------------------------------------------------------
# Notification endpoint
# ---------------------------------------------------------------------------


class TestApiShowNotification:
    def test_reports_success_when_the_tray_notified(self, api: Api) -> None:
        api.tray = cast("TrayIcon", fake_tray())
        result = api.show_notification({"message": "Hello!"})
        assert result["success"] is True

    def test_with_tray_set(self, api: Api) -> None:
        tray = fake_tray()
        api.tray = cast("TrayIcon", tray)
        api.show_notification({"message": "Test message"})
        tray.notify.assert_called_once_with("Test message", "Hello World App")

    def test_reports_failure_without_a_tray(self, api: Api) -> None:
        api.tray = None
        result = api.show_notification({"message": "No tray"})
        assert result["success"] is False

    def test_reports_failure_when_notify_raises(self, api: Api) -> None:
        tray = fake_tray()
        tray.notify.side_effect = RuntimeError("no notification backend")
        api.tray = cast("TrayIcon", tray)
        result = api.show_notification({"message": "Boom"})
        assert result["success"] is False

    def test_missing_message_raises_value_error(self, api: Api) -> None:
        with pytest.raises(ValueError, match="message"):
            api.show_notification({})


# ---------------------------------------------------------------------------
# oRPC subscription handshake
# ---------------------------------------------------------------------------


class TestApiSubscriptionHandshake:
    def test_sub_ready_marks_subscription(self, api: Api) -> None:
        descriptor = api.hub.open(topic="count-1")
        assert api.sub_ready(descriptor[SUB_ID_KEY]) == {"ready": True}
        assert api.hub.topics() == ["count-1"]
        assert api.hub.wait_ready("count-1", timeout=0.05) is True

    def test_sub_cancel_drops_subscription(self, api: Api) -> None:
        descriptor = api.hub.open(topic="count-2")
        assert api.sub_cancel(descriptor[SUB_ID_KEY]) == {"cancelled": True}
        assert api.hub.topics() == []

    def test_attach_window_wires_hub(self, container: DependencyContainer) -> None:
        hub = SubscriptionHub()
        api = Api(container, hub)

        window = FakeWindow()
        api.attach_window(window)
        assert hub.window is window

    def test_attach_window_starts_server_time_clock(
        self, container: DependencyContainer
    ) -> None:
        hub = SubscriptionHub()
        api = Api(container, hub)

        api.attach_window(FakeWindow())
        try:
            assert api._clock._thread is not None
        finally:
            api._clock.stop()

    def test_attach_window_twice_keeps_one_clock_thread(
        self, container: DependencyContainer
    ) -> None:
        """A second attach (a re-created window) must not leave the first clock
        pushing to the window it replaced."""
        hub = SubscriptionHub()
        api = Api(container, hub)

        api.attach_window(FakeWindow())
        first = api._clock._thread
        api.attach_window(FakeWindow())
        second = api._clock._thread
        try:
            assert first is not second
            assert first is not None and not first.is_alive()
            assert second is not None and second.is_alive()
        finally:
            api._clock.stop()


# ---------------------------------------------------------------------------
# Counter stream endpoint
# ---------------------------------------------------------------------------


class TestApiWatchCounter:
    def test_returns_subscription_descriptor(self, api: Api) -> None:
        descriptor = api.watch_counter()
        assert list(descriptor) == [SUB_DESCRIPTOR, SUB_ID_KEY]
        assert isinstance(descriptor[SUB_ID_KEY], str)

    def _frames_for(self, window: FakeWindow, sub_id: str) -> list[Frame]:
        recorded = [
            cast("dict[str, object]", value)
            for key, value in window.state.assignments
            if key == "orpc_frame"
        ]
        return [
            cast("Frame", envelope["frame"]) for envelope in recorded if envelope["id"] == sub_id
        ]

    def test_replays_current_counter_on_ready(self, container: DependencyContainer) -> None:
        import time as _time

        window = FakeWindow()
        hub = SubscriptionHub()
        hub.attach(window)
        api = Api(container, hub)
        api.attach_window(window)

        current = api.get_message()["count"]
        descriptor = api.watch_counter()
        api.sub_ready(descriptor[SUB_ID_KEY])

        deadline = _time.monotonic() + 2.0
        frames = self._frames_for(window, descriptor[SUB_ID_KEY])
        while _time.monotonic() < deadline and not frames:
            _time.sleep(0.05)
            frames = self._frames_for(window, descriptor[SUB_ID_KEY])

        assert frames == [{"event": "message", "data": current}]

    def test_increment_streams_counter_frame_to_subscriber(
        self, container: DependencyContainer
    ) -> None:
        window = FakeWindow()
        hub = SubscriptionHub()
        hub.attach(window)
        api = Api(container, hub)
        api.attach_window(window)

        descriptor = api.watch_counter()
        api.sub_ready(descriptor[SUB_ID_KEY])
        result = api.increment_counter()

        frames = self._frames_for(window, descriptor[SUB_ID_KEY])
        assert {"event": "message", "data": result["count"]} in frames

    def test_cancelled_subscription_is_not_broadcast_to(
        self, container: DependencyContainer
    ) -> None:
        window = FakeWindow()
        hub = SubscriptionHub()
        hub.attach(window)
        api = Api(container, hub)
        api.attach_window(window)

        descriptor = api.watch_counter()
        api.sub_ready(descriptor[SUB_ID_KEY])
        api.sub_cancel(descriptor[SUB_ID_KEY])
        api.increment_counter()

        counter_frames = [
            envelope for key, envelope in window.state.assignments if key == "orpc_frame"
        ]
        assert counter_frames == []


# ---------------------------------------------------------------------------
# Close app
# ---------------------------------------------------------------------------


class TestApiCloseApp:
    def test_close_app_destroys_window(self, api: Api) -> None:
        mock_window = MagicMock()
        with patch("webview.windows", [mock_window]):
            api.close_app()
            mock_window.destroy.assert_called_once()
