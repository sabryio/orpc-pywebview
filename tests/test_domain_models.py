"""Tests for domain models — Pydantic validation and serialization."""

import pytest
from pydantic import ValidationError

from src.domain.models import (
    BackendType,
    FibonacciResponse,
    MessageResponse,
    NotificationResponse,
    RustInfo,
    Statistics,
    StatisticsResponse,
    SystemInfo,
    TextAnalysis,
    TextAnalysisResponse,
)

# ---------------------------------------------------------------------------
# BackendType enum
# ---------------------------------------------------------------------------


class TestBackendType:
    def test_rust_value(self) -> None:
        assert BackendType.RUST.value == "Rust 🦀"

    def test_python_value(self) -> None:
        assert BackendType.PYTHON.value == "Python 🐍"

    def test_is_str_enum(self) -> None:
        assert isinstance(BackendType.RUST, str)
        assert BackendType.RUST == "Rust 🦀"


# ---------------------------------------------------------------------------
# MessageResponse
# ---------------------------------------------------------------------------


class TestMessageResponse:
    def test_create_with_all_fields(self) -> None:
        resp = MessageResponse(
            message="Hello!",
            timestamp="2025-01-01 12:00:00",
            backend=BackendType.RUST,
            count=5,
            state={"counter": 5},
        )
        assert resp.message == "Hello!"
        assert resp.count == 5
        assert resp.state == {"counter": 5}

    def test_state_defaults_to_none(self) -> None:
        resp = MessageResponse(
            message="Hi",
            timestamp="2025-01-01",
            backend=BackendType.PYTHON,
            count=0,
        )
        assert resp.state is None

    def test_backend_serialized_as_value(self) -> None:
        resp = MessageResponse(
            message="Hi",
            timestamp="2025-01-01",
            backend=BackendType.RUST,
            count=1,
        )
        dumped = resp.model_dump()
        assert dumped["backend"] == "Rust 🦀"

    def test_missing_required_field_raises(self) -> None:
        with pytest.raises(ValidationError):
            MessageResponse.model_validate({"message": "Hi", "timestamp": "2025-01-01", "count": 1})


# ---------------------------------------------------------------------------
# TextAnalysis
# ---------------------------------------------------------------------------


class TestTextAnalysis:
    def test_create(self) -> None:
        analysis = TextAnalysis(characters=11, words=2, lines=1)
        assert analysis.characters == 11
        assert analysis.words == 2
        assert analysis.lines == 1

    def test_missing_field_raises(self) -> None:
        with pytest.raises(ValidationError):
            TextAnalysis.model_validate({"characters": 5, "words": 1})


class TestTextAnalysisResponse:
    def test_create(self) -> None:
        analysis = TextAnalysis(characters=5, words=1, lines=1)
        resp = TextAnalysisResponse(analysis=analysis, backend=BackendType.PYTHON)
        assert resp.analysis == analysis
        assert resp.model_dump()["backend"] == "Python 🐍"


# ---------------------------------------------------------------------------
# FibonacciResponse
# ---------------------------------------------------------------------------


class TestFibonacciResponse:
    def test_create(self) -> None:
        resp = FibonacciResponse(result=55, time_ms=0.01, backend=BackendType.RUST)
        assert resp.result == 55
        assert resp.time_ms == pytest.approx(0.01)

    def test_backend_serialized(self) -> None:
        resp = FibonacciResponse(result=0, time_ms=0.0, backend=BackendType.PYTHON)
        assert resp.model_dump()["backend"] == "Python 🐍"


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------


class TestStatistics:
    def test_create(self) -> None:
        stats = Statistics(count=5, mean=3.0, stdev=1.58)
        assert stats.count == 5
        assert stats.mean == pytest.approx(3.0)
        assert stats.stdev == pytest.approx(1.58)


class TestStatisticsResponse:
    def test_create(self) -> None:
        stats = Statistics(count=3, mean=2.0, stdev=1.0)
        resp = StatisticsResponse(stats=stats, backend=BackendType.RUST)
        assert resp.stats == stats
        assert resp.model_dump()["backend"] == "Rust 🦀"


# ---------------------------------------------------------------------------
# SystemInfo
# ---------------------------------------------------------------------------


class TestSystemInfo:
    def test_with_python_version(self) -> None:
        info = SystemInfo(os="Windows", arch="x86_64", python_version="3.12.0")
        assert info.os == "Windows"
        assert info.arch == "x86_64"
        assert info.python_version == "3.12.0"

    def test_python_version_optional(self) -> None:
        info = SystemInfo(os="Linux", arch="x86_64")
        assert info.python_version is None


# ---------------------------------------------------------------------------
# RustInfo
# ---------------------------------------------------------------------------


class TestRustInfo:
    def test_available_with_version(self) -> None:
        info = RustInfo(available=True, version={"version": "0.1.0"})
        assert info.available is True
        assert info.version == {"version": "0.1.0"}
        assert info.error is None

    def test_unavailable_with_error(self) -> None:
        info = RustInfo(available=False, error="Not built")
        assert info.available is False
        assert info.error == "Not built"

    def test_defaults(self) -> None:
        info = RustInfo(available=False)
        assert info.version is None
        assert info.error is None


# ---------------------------------------------------------------------------
# NotificationResponse
# ---------------------------------------------------------------------------


class TestNotificationResponse:
    def test_success_true(self) -> None:
        resp = NotificationResponse(success=True)
        assert resp.success is True
