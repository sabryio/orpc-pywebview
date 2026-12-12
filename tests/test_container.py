"""Tests for the DependencyContainer."""

import pytest

from src.domain.models import BackendType, RustInfo
from src.infrastructure.container import DependencyContainer
from src.infrastructure.repositories import (
    PythonCounterRepository,
    PythonMathCalculator,
    PythonSystemInfoProvider,
    PythonTextAnalyzer,
)
from tests.conftest import RUST_AVAILABLE


@pytest.fixture
def container() -> DependencyContainer:
    """Fresh container instance for each test."""
    return DependencyContainer()


# ---------------------------------------------------------------------------
# Backend detection
# ---------------------------------------------------------------------------


class TestContainerBackendDetection:
    def test_rust_available_matches_native(self) -> None:
        c = DependencyContainer()
        assert c.rust_available == RUST_AVAILABLE

    def test_get_backend_type(self, container: DependencyContainer) -> None:
        expected = BackendType.RUST if RUST_AVAILABLE else BackendType.PYTHON
        assert container.get_backend_type() == expected


# ---------------------------------------------------------------------------
# Repository selection
# ---------------------------------------------------------------------------


class TestContainerRepositories:
    def test_counter_repository_type(self, container: DependencyContainer) -> None:
        repo = container.get_counter_repository()
        if RUST_AVAILABLE:
            from src.infrastructure.repositories import RustCounterRepository

            assert isinstance(repo, RustCounterRepository)
        else:
            assert isinstance(repo, PythonCounterRepository)

    def test_text_analyzer_type(self, container: DependencyContainer) -> None:
        repo = container.get_text_analyzer()
        if RUST_AVAILABLE:
            from src.infrastructure.repositories import RustTextAnalyzer

            assert isinstance(repo, RustTextAnalyzer)
        else:
            assert isinstance(repo, PythonTextAnalyzer)

    def test_math_calculator_type(self, container: DependencyContainer) -> None:
        repo = container.get_math_calculator()
        if RUST_AVAILABLE:
            from src.infrastructure.repositories import RustMathCalculator

            assert isinstance(repo, RustMathCalculator)
        else:
            assert isinstance(repo, PythonMathCalculator)

    def test_system_info_provider_type(self, container: DependencyContainer) -> None:
        repo = container.get_system_info_provider()
        if RUST_AVAILABLE:
            from src.infrastructure.repositories import RustSystemInfoProvider

            assert isinstance(repo, RustSystemInfoProvider)
        else:
            assert isinstance(repo, PythonSystemInfoProvider)


# ---------------------------------------------------------------------------
# Rust info
# ---------------------------------------------------------------------------


class TestContainerRustInfo:
    def test_get_rust_info_when_available(self, container: DependencyContainer) -> None:
        if not RUST_AVAILABLE:
            pytest.skip("Rust core not available")

        info = container.get_rust_info()
        assert isinstance(info, RustInfo)
        assert info.available is True
        assert info.version is not None
        assert "version" in info.version

    def test_get_rust_info_when_unavailable(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """When Rust is not available, get_rust_info returns unavailable."""
        from src.infrastructure import rust_wrapper

        def raise_import_error() -> None:
            raise ImportError("Rust not available")

        monkeypatch.setattr(rust_wrapper, "get_rust_core", raise_import_error)

        c = DependencyContainer()
        info = c.get_rust_info()

        assert isinstance(info, RustInfo)
        assert info.available is False


# ---------------------------------------------------------------------------
# Python fallback
# ---------------------------------------------------------------------------


class TestContainerPythonFallback:
    def test_falls_back_to_python_when_rust_unavailable(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Container selects Python repos when Rust import fails."""
        from src.infrastructure import rust_wrapper

        def raise_import_error() -> None:
            raise ImportError("Simulated: Rust not available")

        monkeypatch.setattr(rust_wrapper, "get_rust_core", raise_import_error)

        c = DependencyContainer()

        assert c.rust_available is False
        assert c.get_backend_type() == BackendType.PYTHON
        assert isinstance(c.get_counter_repository(), PythonCounterRepository)
        assert isinstance(c.get_text_analyzer(), PythonTextAnalyzer)
        assert isinstance(c.get_math_calculator(), PythonMathCalculator)
        assert isinstance(c.get_system_info_provider(), PythonSystemInfoProvider)


# ---------------------------------------------------------------------------
# Functional smoke tests through the container
# ---------------------------------------------------------------------------


class TestContainerFunctional:
    def test_counter_increments(self, container: DependencyContainer) -> None:
        repo = container.get_counter_repository()
        assert repo.increment() == 1
        assert repo.increment() == 2

    def test_text_analyzer_returns_analysis(self, container: DependencyContainer) -> None:
        repo = container.get_text_analyzer()
        result = repo.analyze("hello world")
        assert result.characters == 11
        assert result.words == 2

    def test_math_fibonacci(self, container: DependencyContainer) -> None:
        repo = container.get_math_calculator()
        assert repo.fibonacci(10) == 55

    def test_math_calculate_stats(self, container: DependencyContainer) -> None:
        repo = container.get_math_calculator()
        result = repo.calculate_stats([1.0, 2.0, 3.0, 4.0, 5.0])
        assert result.count == 5
        assert result.mean == pytest.approx(3.0)

    def test_system_info(self, container: DependencyContainer) -> None:
        repo = container.get_system_info_provider()
        result = repo.get_system_info()
        assert result.os != ""
        assert result.arch != ""
