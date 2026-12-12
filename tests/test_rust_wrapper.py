"""Tests for the RustCore type-safe wrapper.

Skipped entirely when the Rust core is not built.
"""

import json

import pytest

from src.infrastructure.rust_wrapper import (
    RustCore,
    StateData,
    StatisticsData,
    SystemInfoData,
    TextAnalysisData,
    VersionInfoData,
    get_rust_core,
)
from tests.conftest import RUST_AVAILABLE

pytestmark = pytest.mark.skipif(not RUST_AVAILABLE, reason="Rust core not available")


@pytest.fixture(scope="module")
def core() -> RustCore:
    """Module-scoped RustCore instance."""
    return RustCore()


# ---------------------------------------------------------------------------
# State management
# ---------------------------------------------------------------------------


class TestStateManagement:
    def test_init_state_returns_state_data(self, core: RustCore) -> None:
        result = core.init_state()
        assert isinstance(result, StateData)
        assert result.counter == 0
        assert result.messages_sent == 0
        assert result.start_time != ""

    def test_get_state_after_init(self, core: RustCore) -> None:
        core.init_state()
        result = core.get_state()
        assert result is not None
        assert isinstance(result, StateData)
        assert result.counter >= 0

    def test_increment_counter(self, core: RustCore) -> None:
        core.init_state()
        val1 = core.increment_counter()
        val2 = core.increment_counter()
        assert val2 == val1 + 1


# ---------------------------------------------------------------------------
# String processing
# ---------------------------------------------------------------------------


class TestStringProcessing:
    def test_format_message(self, core: RustCore) -> None:
        result = core.format_message("Alice", 5)
        assert "Alice" in result
        assert "5" in result

    def test_analyze_text(self, core: RustCore) -> None:
        result = core.analyze_text("hello world")
        assert isinstance(result, TextAnalysisData)
        assert result.characters == 11
        assert result.words == 2
        assert result.lines >= 1
        assert result.unique_words == 2
        assert result.avg_word_length == 5.0

    def test_batch_uppercase(self, core: RustCore) -> None:
        result = core.batch_uppercase(["hello", "world"])
        assert result == ["HELLO", "WORLD"]

    def test_batch_uppercase_empty(self, core: RustCore) -> None:
        result = core.batch_uppercase([])
        assert result == []


# ---------------------------------------------------------------------------
# JSON operations
# ---------------------------------------------------------------------------


class TestJsonOperations:
    def test_parse_valid_json(self, core: RustCore) -> None:
        result = core.parse_json('{"key": "value"}')
        assert isinstance(result, dict)
        assert result["key"] == "value"

    def test_parse_json_pretty_prints(self, core: RustCore) -> None:
        result = core.parse_json('{"a":1,"b":2}')
        # Pretty-printed JSON has newlines
        assert "\n" in result or result == json.loads('{"a":1,"b":2}')

    def test_parse_invalid_json_raises(self, core: RustCore) -> None:
        with pytest.raises(ValueError, match="Invalid JSON"):
            core.parse_json("not json")


# ---------------------------------------------------------------------------
# Mathematical operations
# ---------------------------------------------------------------------------


class TestMathOperations:
    def test_calculate_stats(self, core: RustCore) -> None:
        result = core.calculate_stats([1.0, 2.0, 3.0, 4.0, 5.0])
        assert isinstance(result, StatisticsData)
        assert result.count == 5
        assert result.mean == pytest.approx(3.0)
        assert result.std_dev > 0
        assert result.min == 1.0
        assert result.max == 5.0

    def test_calculate_stats_empty_raises(self, core: RustCore) -> None:
        with pytest.raises(ValueError, match="Empty list"):
            core.calculate_stats([])

    @pytest.mark.parametrize(
        "n,expected",
        [(0, 0), (1, 1), (10, 55), (20, 6765), (50, 12586269025)],
    )
    def test_fibonacci(self, core: RustCore, n: int, expected: int) -> None:
        assert core.fibonacci(n) == expected

    def test_fibonacci_too_large_raises(self, core: RustCore) -> None:
        with pytest.raises(ValueError, match="too large"):
            core.fibonacci(94)

    def test_simple_hash(self, core: RustCore) -> None:
        h1 = core.simple_hash("hello")
        h2 = core.simple_hash("hello")
        h3 = core.simple_hash("world")
        assert h1 == h2
        assert h1 != h3
        assert isinstance(h1, int)


# ---------------------------------------------------------------------------
# System utilities
# ---------------------------------------------------------------------------


class TestSystemUtilities:
    def test_get_system_info(self, core: RustCore) -> None:
        result = core.get_system_info()
        assert isinstance(result, SystemInfoData)
        assert result.os != ""
        assert result.arch != ""
        assert result.timestamp != ""

    def test_version_info(self, core: RustCore) -> None:
        result = core.version_info()
        assert isinstance(result, VersionInfoData)
        assert result.version != ""
        assert result.rust_edition != ""
        assert result.pyo3_version != ""
        assert len(result.features) > 0


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------


class TestSingleton:
    def test_get_rust_core_returns_instance(self) -> None:
        instance = get_rust_core()
        assert isinstance(instance, RustCore)

    def test_get_rust_core_returns_same_instance(self) -> None:
        a = get_rust_core()
        b = get_rust_core()
        assert a is b


# ---------------------------------------------------------------------------
# Import error when Rust not available
# ---------------------------------------------------------------------------


class TestRustCoreImportError:
    def test_init_raises_when_native_none(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """When _native is None, RustCore should raise ImportError."""
        import src.hello_core

        monkeypatch.setattr(src.hello_core, "_native", None)

        with pytest.raises(ImportError, match="Rust core module"):
            RustCore()
