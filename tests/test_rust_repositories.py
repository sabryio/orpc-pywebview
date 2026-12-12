"""Tests for Rust-backed repository implementations.

Skipped entirely when the Rust core is not built.
"""

import pytest

from src.domain.models import Statistics, SystemInfo, TextAnalysis
from src.infrastructure.repositories import (
    RustCounterRepository,
    RustMathCalculator,
    RustSystemInfoProvider,
    RustTextAnalyzer,
)
from src.infrastructure.rust_wrapper import RustCore
from tests.conftest import RUST_AVAILABLE

pytestmark = pytest.mark.skipif(not RUST_AVAILABLE, reason="Rust core not available")


@pytest.fixture(scope="module")
def rust_core_instance() -> RustCore:
    """Module-scoped RustCore for all Rust repo tests."""
    return RustCore()


# ---------------------------------------------------------------------------
# RustCounterRepository
# ---------------------------------------------------------------------------


class TestRustCounterRepository:
    def test_increment_starts_at_1(self, rust_core_instance: RustCore) -> None:
        repo = RustCounterRepository(rust_core_instance)
        assert repo.increment() == 1

    def test_increment_sequential(self, rust_core_instance: RustCore) -> None:
        repo = RustCounterRepository(rust_core_instance)
        assert repo.increment() == 1
        assert repo.increment() == 2
        assert repo.increment() == 3

    def test_get_count_reads_without_mutating(self, rust_core_instance: RustCore) -> None:
        repo = RustCounterRepository(rust_core_instance)
        assert repo.get_count() == 0
        repo.increment()
        assert repo.get_count() == 1
        assert repo.get_count() == 1  # read is idempotent

    def test_get_state_returns_dict(self, rust_core_instance: RustCore) -> None:
        repo = RustCounterRepository(rust_core_instance)
        repo.increment()
        state = repo.get_state()
        assert state is not None
        assert "counter" in state
        counter = state["counter"]
        assert isinstance(counter, int)
        assert counter >= 1

    def test_get_state_has_expected_keys(self, rust_core_instance: RustCore) -> None:
        repo = RustCounterRepository(rust_core_instance)
        state = repo.get_state()
        assert state is not None
        assert "counter" in state
        assert "messages_sent" in state
        assert "start_time" in state


# ---------------------------------------------------------------------------
# RustTextAnalyzer
# ---------------------------------------------------------------------------


class TestRustTextAnalyzer:
    @pytest.mark.parametrize(
        "text,min_chars,min_words,min_lines",
        [
            ("hello", 5, 1, 1),
            ("hello world", 11, 2, 1),
            ("hello\nworld", 11, 2, 2),
        ],
    )
    def test_analyze(
        self,
        rust_core_instance: RustCore,
        text: str,
        min_chars: int,
        min_words: int,
        min_lines: int,
    ) -> None:
        analyzer = RustTextAnalyzer(rust_core_instance)
        result = analyzer.analyze(text)
        assert isinstance(result, TextAnalysis)
        assert result.characters == min_chars
        assert result.words == min_words
        assert result.lines == min_lines


# ---------------------------------------------------------------------------
# RustMathCalculator
# ---------------------------------------------------------------------------


class TestRustMathCalculator:
    @pytest.mark.parametrize(
        "n,expected",
        [(0, 0), (1, 1), (2, 1), (10, 55), (20, 6765)],
    )
    def test_fibonacci(self, rust_core_instance: RustCore, n: int, expected: int) -> None:
        calc = RustMathCalculator(rust_core_instance)
        assert calc.fibonacci(n) == expected

    def test_calculate_stats_normal(self, rust_core_instance: RustCore) -> None:
        calc = RustMathCalculator(rust_core_instance)
        result = calc.calculate_stats([1.0, 2.0, 3.0, 4.0, 5.0])
        assert isinstance(result, Statistics)
        assert result.count == 5
        assert result.mean == pytest.approx(3.0)
        assert result.stdev > 0

    def test_calculate_stats_single_element(self, rust_core_instance: RustCore) -> None:
        calc = RustMathCalculator(rust_core_instance)
        result = calc.calculate_stats([42.0])
        assert result.count == 1
        assert result.mean == pytest.approx(42.0)
        assert result.stdev == 0

    def test_calculate_stats_empty_raises(self, rust_core_instance: RustCore) -> None:
        calc = RustMathCalculator(rust_core_instance)
        with pytest.raises(ValueError, match="Empty list"):
            calc.calculate_stats([])

    def test_fibonacci_too_large_raises(self, rust_core_instance: RustCore) -> None:
        calc = RustMathCalculator(rust_core_instance)
        with pytest.raises(ValueError, match="too large"):
            calc.fibonacci(94)


# ---------------------------------------------------------------------------
# RustSystemInfoProvider
# ---------------------------------------------------------------------------


class TestRustSystemInfoProvider:
    def test_get_system_info(self, rust_core_instance: RustCore) -> None:
        provider = RustSystemInfoProvider(rust_core_instance)
        result = provider.get_system_info()
        assert isinstance(result, SystemInfo)
        assert result.os != ""
        assert result.arch != ""
