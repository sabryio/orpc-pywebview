"""Tests for the API controller (presentation layer)."""

from unittest.mock import MagicMock, patch

import pytest

from src.infrastructure.container import DependencyContainer
from src.presentation import Api
from tests.conftest import RUST_AVAILABLE


@pytest.fixture
def container():
    """Real container — uses Rust if available, Python otherwise."""
    return DependencyContainer()


@pytest.fixture
def api(container):
    """Api instance wired to the real container."""
    return Api(container)


# ---------------------------------------------------------------------------
# Message endpoint
# ---------------------------------------------------------------------------


class TestApiGetMessage:
    def test_returns_dict_with_required_keys(self, api):
        result = api.get_message()
        assert isinstance(result, dict)
        assert "message" in result
        assert "timestamp" in result
        assert "backend" in result
        assert "count" in result

    def test_message_contains_greeting(self, api):
        result = api.get_message()
        assert "Hello" in result["message"]

    def test_count_increments(self, api):
        r1 = api.get_message()
        r2 = api.get_message()
        assert r2["count"] == r1["count"] + 1

    def test_backend_value(self, api):
        result = api.get_message()
        expected = "Rust 🦀" if RUST_AVAILABLE else "Python 🐍"
        assert result["backend"] == expected


# ---------------------------------------------------------------------------
# Text analysis endpoint
# ---------------------------------------------------------------------------


class TestApiAnalyzeText:
    def test_returns_dict_with_analysis(self, api):
        result = api.analyze_text("hello world")
        assert isinstance(result, dict)
        assert "analysis" in result
        assert "backend" in result

    def test_analysis_fields(self, api):
        result = api.analyze_text("hello world")
        analysis = result["analysis"]
        assert analysis["characters"] == 11
        assert analysis["words"] == 2

    def test_empty_text(self, api):
        result = api.analyze_text("")
        assert result["analysis"]["words"] == 0


# ---------------------------------------------------------------------------
# Fibonacci endpoint
# ---------------------------------------------------------------------------


class TestApiCalculateFibonacci:
    @pytest.mark.parametrize("n,expected", [(0, 0), (1, 1), (10, 55), (20, 6765)])
    def test_fibonacci(self, api, n, expected):
        result = api.calculate_fibonacci(n)
        assert result["result"] == expected
        assert result["time_ms"] >= 0
        assert "backend" in result

    def test_fibonacci_too_large_raises(self, api):
        with pytest.raises(ValueError, match="too large"):
            api.calculate_fibonacci(94)


# ---------------------------------------------------------------------------
# Statistics endpoint
# ---------------------------------------------------------------------------


class TestApiCalculateStats:
    def test_normal(self, api):
        result = api.calculate_stats([1.0, 2.0, 3.0, 4.0, 5.0])
        assert result["stats"]["count"] == 5
        assert result["stats"]["mean"] == pytest.approx(3.0)
        assert "backend" in result

    def test_single_element(self, api):
        result = api.calculate_stats([42.0])
        assert result["stats"]["count"] == 1
        assert result["stats"]["stdev"] == 0

    def test_empty_raises(self, api):
        if RUST_AVAILABLE:
            with pytest.raises(ValueError, match="Empty list"):
                api.calculate_stats([])
        else:
            import statistics

            with pytest.raises(statistics.StatisticsError):
                api.calculate_stats([])


# ---------------------------------------------------------------------------
# System info endpoint
# ---------------------------------------------------------------------------


class TestApiGetSystemInfo:
    def test_returns_dict(self, api):
        result = api.get_system_info()
        assert isinstance(result, dict)
        assert "os" in result
        assert "arch" in result

    def test_os_is_nonempty(self, api):
        result = api.get_system_info()
        assert result["os"] != ""


# ---------------------------------------------------------------------------
# Rust info endpoint
# ---------------------------------------------------------------------------


class TestApiGetRustInfo:
    def test_returns_dict(self, api):
        result = api.get_rust_info()
        assert isinstance(result, dict)
        assert "available" in result
        assert isinstance(result["available"], bool)

    def test_available_matches_rust_status(self, api):
        result = api.get_rust_info()
        assert result["available"] == RUST_AVAILABLE


# ---------------------------------------------------------------------------
# Notification endpoint
# ---------------------------------------------------------------------------


class TestApiShowNotification:
    def test_returns_success_true(self, api):
        result = api.show_notification("Hello!")
        assert result["success"] is True

    def test_with_tray_set(self, api):
        api.tray = MagicMock()
        api.show_notification("Test message")
        api.tray.notify.assert_called_once_with("Test message", "Hello World App")

    def test_without_tray_does_not_raise(self, api):
        api.tray = None
        result = api.show_notification("No tray")
        assert result["success"] is True


# ---------------------------------------------------------------------------
# Close app
# ---------------------------------------------------------------------------


class TestApiCloseApp:
    def test_close_app_destroys_window(self, api):
        mock_window = MagicMock()
        with patch("webview.windows", [mock_window]):
            api.close_app()
            mock_window.destroy.assert_called_once()
