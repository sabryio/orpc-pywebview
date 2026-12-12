"""Shared test fixtures and helpers."""

import pytest

from src.domain.interfaces import (
    ICounterRepository,
    IMathCalculator,
    ISystemInfoProvider,
    ITextAnalyzer,
)
from src.domain.models import Statistics, SystemInfo, TextAnalysis

# ---------------------------------------------------------------------------
# Rust availability check (module-level constant for skipif markers)
# ---------------------------------------------------------------------------


def _is_rust_available() -> bool:
    try:
        from src.hello_core import _native

        return _native is not None
    except ImportError:
        return False


RUST_AVAILABLE = _is_rust_available()


# ---------------------------------------------------------------------------
# Fake repositories — satisfy interfaces for isolated service testing
# ---------------------------------------------------------------------------


class FakeCounterRepository(ICounterRepository):
    """Fake counter repository with controllable state."""

    def __init__(self, count: int = 0, state: dict[str, object] | None = None) -> None:
        self._counter = count
        self._state = state

    def increment(self) -> int:
        self._counter += 1
        return self._counter

    def get_count(self) -> int:
        return self._counter

    def get_state(self) -> dict[str, object] | None:
        return self._state


class FakeTextAnalyzer(ITextAnalyzer):
    """Fake text analyzer returning a fixed result."""

    def __init__(self, analysis: TextAnalysis | None = None) -> None:
        self._analysis = analysis or TextAnalysis(characters=0, words=0, lines=0)

    def analyze(self, text: str) -> TextAnalysis:
        return self._analysis


class FakeMathCalculator(IMathCalculator):
    """Fake math calculator with controllable results."""

    def __init__(self, fib_result: int = 0, stats: Statistics | None = None) -> None:
        self._fib_result = fib_result
        self._stats = stats or Statistics(count=0, mean=0.0, stdev=0.0)

    def fibonacci(self, n: int) -> int:
        return self._fib_result

    def calculate_stats(self, numbers: list[float]) -> Statistics:
        return self._stats


class FakeSystemInfoProvider(ISystemInfoProvider):
    """Fake system info provider returning a fixed result."""

    def __init__(self, info: SystemInfo | None = None) -> None:
        self._info = info or SystemInfo(os="test", arch="test")

    def get_system_info(self) -> SystemInfo:
        return self._info


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def fake_counter() -> FakeCounterRepository:
    return FakeCounterRepository()


@pytest.fixture
def fake_text_analyzer() -> FakeTextAnalyzer:
    return FakeTextAnalyzer()


@pytest.fixture
def fake_math_calculator() -> FakeMathCalculator:
    return FakeMathCalculator()


@pytest.fixture
def fake_system_info() -> FakeSystemInfoProvider:
    return FakeSystemInfoProvider()


@pytest.fixture
def rust_core() -> object:
    """Return a RustCore instance if Rust is available, else skip."""
    if not RUST_AVAILABLE:
        pytest.skip("Rust core not available")
    from src.infrastructure.rust_wrapper import RustCore

    return RustCore()
