"""Tests for Python fallback repository implementations."""

import statistics

import pytest

from src.domain.models import Statistics, SystemInfo, TextAnalysis
from src.infrastructure.repositories import (
    PythonCounterRepository,
    PythonMathCalculator,
    PythonSystemInfoProvider,
    PythonTextAnalyzer,
)

# ---------------------------------------------------------------------------
# PythonCounterRepository
# ---------------------------------------------------------------------------


class TestPythonCounterRepository:
    def test_increment_starts_at_1(self) -> None:
        repo = PythonCounterRepository()
        assert repo.increment() == 1

    def test_increment_sequential(self) -> None:
        repo = PythonCounterRepository()
        assert repo.increment() == 1
        assert repo.increment() == 2
        assert repo.increment() == 3

    def test_get_count_returns_current_value(self) -> None:
        repo = PythonCounterRepository()
        assert repo.get_count() == 0
        repo.increment()
        repo.increment()
        assert repo.get_count() == 2

    def test_get_state_returns_none(self) -> None:
        repo = PythonCounterRepository()
        assert repo.get_state() is None


# ---------------------------------------------------------------------------
# PythonTextAnalyzer
# ---------------------------------------------------------------------------


class TestPythonTextAnalyzer:
    @pytest.mark.parametrize(
        "text,expected_chars,expected_words,expected_lines",
        [
            ("hello", 5, 1, 1),
            ("hello world", 11, 2, 1),
            ("hello\nworld", 11, 2, 2),
            ("", 0, 0, 1),
            ("one two three four", 18, 4, 1),
        ],
    )
    def test_analyze(
        self, text: str, expected_chars: int, expected_words: int, expected_lines: int
    ) -> None:
        analyzer = PythonTextAnalyzer()
        result = analyzer.analyze(text)
        assert isinstance(result, TextAnalysis)
        assert result.characters == expected_chars
        assert result.words == expected_words
        assert result.lines == expected_lines


# ---------------------------------------------------------------------------
# PythonMathCalculator
# ---------------------------------------------------------------------------


class TestPythonMathCalculator:
    @pytest.mark.parametrize(
        "n,expected",
        [(0, 0), (1, 1), (2, 1), (10, 55), (20, 6765), (50, 12586269025)],
    )
    def test_fibonacci(self, n: int, expected: int) -> None:
        calc = PythonMathCalculator()
        assert calc.fibonacci(n) == expected

    def test_calculate_stats_normal(self) -> None:
        calc = PythonMathCalculator()
        result = calc.calculate_stats([1.0, 2.0, 3.0, 4.0, 5.0])
        assert isinstance(result, Statistics)
        assert result.count == 5
        assert result.mean == pytest.approx(3.0)
        assert result.stdev == pytest.approx(statistics.stdev([1, 2, 3, 4, 5]))

    def test_calculate_stats_single_element(self) -> None:
        calc = PythonMathCalculator()
        result = calc.calculate_stats([42.0])
        assert result.count == 1
        assert result.mean == pytest.approx(42.0)
        assert result.stdev == 0

    def test_calculate_stats_empty_raises(self) -> None:
        calc = PythonMathCalculator()
        with pytest.raises(statistics.StatisticsError):
            calc.calculate_stats([])


# ---------------------------------------------------------------------------
# PythonSystemInfoProvider
# ---------------------------------------------------------------------------


class TestPythonSystemInfoProvider:
    def test_get_system_info(self) -> None:
        provider = PythonSystemInfoProvider()
        result = provider.get_system_info()
        assert isinstance(result, SystemInfo)
        assert result.os != ""
        assert result.arch != ""
        assert result.python_version is not None
        assert "." in result.python_version  # looks like a version string
