"""Python fallback repository implementations."""

import platform
import statistics
from typing import Any

from ...domain.interfaces import (
    ICounterRepository,
    IMathCalculator,
    ISystemInfoProvider,
    ITextAnalyzer,
)
from ...domain.models import Statistics, SystemInfo, TextAnalysis


class PythonCounterRepository(ICounterRepository):
    """Python-based counter implementation."""

    def __init__(self):
        self._counter = 0

    def increment(self) -> int:
        self._counter += 1
        return self._counter

    def get_count(self) -> int:
        return self._counter

    def get_state(self) -> dict[str, Any] | None:
        return None


class PythonTextAnalyzer(ITextAnalyzer):
    """Python-based text analyzer."""

    def analyze(self, text: str) -> TextAnalysis:
        words = text.split()
        total_word_length = sum(len(word) for word in words)
        return TextAnalysis(
            characters=len(text),
            words=len(words),
            lines=text.count("\n") + 1,
            unique_words=len(set(words)),
            avg_word_length=total_word_length / len(words) if words else 0.0,
        )


class PythonMathCalculator(IMathCalculator):
    """Python-based mathematical calculator."""

    def fibonacci(self, n: int) -> int:
        # Same ceiling as the Rust core: fib(94) no longer fits in a u64.
        if n > 93:
            raise ValueError("Number too large (max 93)")
        if n <= 1:
            return n
        a, b = 0, 1
        for _ in range(2, n + 1):
            a, b = b, a + b
        return b

    def calculate_stats(self, numbers: list[float]) -> Statistics:
        return Statistics(
            count=len(numbers),
            mean=statistics.mean(numbers),
            stdev=statistics.stdev(numbers) if len(numbers) > 1 else 0,
        )


class PythonSystemInfoProvider(ISystemInfoProvider):
    """Python-based system info provider."""

    def get_system_info(self) -> SystemInfo:
        return SystemInfo(
            os=platform.system(),
            arch=platform.machine(),
            python_version=platform.python_version(),
        )
