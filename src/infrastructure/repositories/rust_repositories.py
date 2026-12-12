"""Rust-based repository implementations."""

import platform

from ...domain.interfaces import (
    ICounterRepository,
    IMathCalculator,
    ISystemInfoProvider,
    ITextAnalyzer,
)
from ...domain.models import Statistics, SystemInfo, TextAnalysis
from ..rust_wrapper import RustCore


class RustCounterRepository(ICounterRepository):
    """Rust-based counter implementation."""

    def __init__(self, rust_core: RustCore) -> None:
        self._core = rust_core
        self._core.init_state()

    def increment(self) -> int:
        return self._core.increment_counter()

    def get_count(self) -> int:
        state = self._core.get_state()
        return state.counter if state is not None else 0

    def get_state(self) -> dict[str, object] | None:
        result = self._core.get_state()
        return result.model_dump() if result is not None else None


class RustTextAnalyzer(ITextAnalyzer):
    """Rust-based text analyzer."""

    def __init__(self, rust_core: RustCore) -> None:
        self._core = rust_core

    def analyze(self, text: str) -> TextAnalysis:
        result = self._core.analyze_text(text)
        return TextAnalysis(
            characters=result.characters,
            words=result.words,
            lines=result.lines,
            unique_words=result.unique_words,
            avg_word_length=result.avg_word_length,
        )


class RustMathCalculator(IMathCalculator):
    """Rust-based mathematical calculator."""

    def __init__(self, rust_core: RustCore) -> None:
        self._core = rust_core

    def fibonacci(self, n: int) -> int:
        return self._core.fibonacci(n)

    def calculate_stats(self, numbers: list[float]) -> Statistics:
        result = self._core.calculate_stats(numbers)
        return Statistics(count=result.count, mean=result.mean, stdev=result.std_dev)


class RustSystemInfoProvider(ISystemInfoProvider):
    """Rust-based system info provider."""

    def __init__(self, rust_core: RustCore) -> None:
        self._core = rust_core

    def get_system_info(self) -> SystemInfo:
        info = self._core.get_system_info()
        # The Rust provider reports OS and architecture; the Python runtime
        # version is still the interpreter the app is running on, so fill it
        # in here instead of dropping the field from the response.
        return SystemInfo(
            os=info.os,
            arch=info.arch,
            python_version=platform.python_version(),
        )
