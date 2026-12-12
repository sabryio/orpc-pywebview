"""Tests for application services — business logic with fake repositories."""

from datetime import datetime

import pytest

from src.application.services import (
    MathService,
    MessageService,
    SystemService,
    TextAnalysisService,
)
from src.domain.models import BackendType, Statistics, SystemInfo, TextAnalysis
from tests.conftest import (
    FakeCounterRepository,
    FakeMathCalculator,
    FakeSystemInfoProvider,
    FakeTextAnalyzer,
)

# ---------------------------------------------------------------------------
# MessageService
# ---------------------------------------------------------------------------


class TestMessageService:
    def test_get_message_default_name(self) -> None:
        repo = FakeCounterRepository(count=0, state={"counter": 1})
        service = MessageService(repo, BackendType.PYTHON)
        result = service.get_message()

        assert result.message == "🚀 Hello, World! You've clicked 0 times."
        assert result.count == 0
        assert result.backend == BackendType.PYTHON
        assert result.state == {"counter": 1}

    def test_get_message_custom_name(self) -> None:
        repo = FakeCounterRepository(count=4)
        service = MessageService(repo, BackendType.PYTHON)
        result = service.get_message("Alice")

        assert result.message == "🚀 Hello, Alice! You've clicked 4 times."
        assert result.count == 4

    def test_get_message_does_not_increment_counter(self) -> None:
        repo = FakeCounterRepository(count=10)
        service = MessageService(repo, BackendType.PYTHON)
        first = service.get_message()
        second = service.get_message()

        assert repo._counter == 10
        assert first.count == second.count == 10

    def test_increment_advances_counter(self) -> None:
        repo = FakeCounterRepository(count=10)
        service = MessageService(repo, BackendType.PYTHON)

        assert service.increment() == 11
        assert service.increment() == 12
        assert repo._counter == 12

    def test_current_count_reads_without_mutating(self) -> None:
        repo = FakeCounterRepository(count=7)
        service = MessageService(repo, BackendType.PYTHON)

        assert service.current_count() == 7
        assert repo._counter == 7

    def test_state_exposes_repository_state(self) -> None:
        repo = FakeCounterRepository(count=2, state={"counter": 2})
        service = MessageService(repo, BackendType.PYTHON)

        assert service.state() == {"counter": 2}
        assert repo._counter == 2

    def test_get_message_state_none(self) -> None:
        repo = FakeCounterRepository(state=None)
        service = MessageService(repo, BackendType.PYTHON)
        result = service.get_message()

        assert result.state is None

    def test_timestamp_is_string(self) -> None:
        repo = FakeCounterRepository()
        service = MessageService(repo, BackendType.PYTHON)
        result = service.get_message()

        assert isinstance(result.timestamp, str)
        # Should parse as a valid datetime
        datetime.strptime(result.timestamp, "%Y-%m-%d %H:%M:%S")

    def test_rust_backend_uses_python_fallback_when_no_rust(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """When Rust is not available, MessageService falls back to Python format."""
        # Force ImportError for _native
        import src.hello_core

        monkeypatch.setattr(src.hello_core, "_native", None, raising=False)

        repo = FakeCounterRepository(count=0)
        service = MessageService(repo, BackendType.RUST)
        result = service.get_message("Test")

        assert "🚀 Hello, Test! You've clicked 0 times." in result.message

    def test_rust_backend_uses_native_format(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """When Rust is available, MessageService uses _native.format_message."""
        from tests.conftest import RUST_AVAILABLE

        if not RUST_AVAILABLE:
            pytest.skip("Rust core not available")

        repo = FakeCounterRepository(count=0)
        service = MessageService(repo, BackendType.RUST)
        result = service.get_message("Rust")

        # Rust format includes the time in brackets
        assert "🚀 Hello, Rust!" in result.message
        assert "clicked 0 times" in result.message


# ---------------------------------------------------------------------------
# TextAnalysisService
# ---------------------------------------------------------------------------


class TestTextAnalysisService:
    def test_analyze_text_returns_response(self) -> None:
        analysis = TextAnalysis(characters=11, words=2, lines=1)
        analyzer = FakeTextAnalyzer(analysis=analysis)
        service = TextAnalysisService(analyzer, BackendType.PYTHON)

        result = service.analyze_text("hello world")

        assert result.analysis == analysis
        assert result.backend == BackendType.PYTHON

    def test_analyze_text_serializes_backend_as_value(self) -> None:
        analyzer = FakeTextAnalyzer()
        service = TextAnalysisService(analyzer, BackendType.RUST)

        result = service.analyze_text("test")

        assert result.model_dump()["backend"] == "Rust 🦀"


# ---------------------------------------------------------------------------
# MathService
# ---------------------------------------------------------------------------


class TestMathService:
    def test_calculate_fibonacci(self) -> None:
        calc = FakeMathCalculator(fib_result=55)
        service = MathService(calc, BackendType.PYTHON)

        result = service.calculate_fibonacci(10)

        assert result.result == 55
        assert result.time_ms >= 0
        assert result.backend == BackendType.PYTHON

    def test_calculate_statistics(self) -> None:
        stats = Statistics(count=5, mean=3.0, stdev=1.58)
        calc = FakeMathCalculator(stats=stats)
        service = MathService(calc, BackendType.RUST)

        result = service.calculate_statistics([1.0, 2.0, 3.0, 4.0, 5.0])

        assert result.stats == stats
        assert result.backend == BackendType.RUST

    def test_calculate_statistics_serializes_backend(self) -> None:
        calc = FakeMathCalculator()
        service = MathService(calc, BackendType.PYTHON)

        result = service.calculate_statistics([1.0])

        assert result.model_dump()["backend"] == "Python 🐍"


# ---------------------------------------------------------------------------
# SystemService
# ---------------------------------------------------------------------------


class TestSystemService:
    def test_get_system_info(self) -> None:
        info = SystemInfo(os="Linux", arch="x86_64", python_version="3.12.0")
        provider = FakeSystemInfoProvider(info=info)
        service = SystemService(provider)

        result = service.get_system_info()

        assert result == info
        assert result.os == "Linux"
        assert result.arch == "x86_64"
