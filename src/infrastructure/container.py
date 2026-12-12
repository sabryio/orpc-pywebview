"""Dependency injection container."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..domain.interfaces import (
    ICounterRepository,
    IMathCalculator,
    ISystemInfoProvider,
    ITextAnalyzer,
)
from ..domain.models import BackendType, RustInfo
from .repositories import (
    PythonCounterRepository,
    PythonMathCalculator,
    PythonSystemInfoProvider,
    PythonTextAnalyzer,
    RustCounterRepository,
    RustMathCalculator,
    RustSystemInfoProvider,
    RustTextAnalyzer,
)

if TYPE_CHECKING:
    from .rust_wrapper import RustCore


class DependencyContainer:
    """Dependency injection container."""

    def __init__(self) -> None:
        self.rust_available = False
        self._rust_core: RustCore | None = None
        self._init_rust_core()

    def _init_rust_core(self) -> None:
        """Initialize Rust core if available."""
        try:
            from .rust_wrapper import get_rust_core

            self._rust_core = get_rust_core()
            self.rust_available = True
            print("[OK] Using Rust core for performance")
        except ImportError:
            self.rust_available = False
            print("[!] Rust core not found, using pure Python (slower)")
            print("  Build it with: task build:rust")

    def get_counter_repository(self) -> ICounterRepository:
        """Get counter repository implementation."""
        if self.rust_available and self._rust_core is not None:
            return RustCounterRepository(self._rust_core)
        return PythonCounterRepository()

    def get_text_analyzer(self) -> ITextAnalyzer:
        """Get text analyzer implementation."""
        if self.rust_available and self._rust_core is not None:
            return RustTextAnalyzer(self._rust_core)
        return PythonTextAnalyzer()

    def get_math_calculator(self) -> IMathCalculator:
        """Get math calculator implementation."""
        if self.rust_available and self._rust_core is not None:
            return RustMathCalculator(self._rust_core)
        return PythonMathCalculator()

    def get_system_info_provider(self) -> ISystemInfoProvider:
        """Get system info provider implementation."""
        if self.rust_available and self._rust_core is not None:
            return RustSystemInfoProvider(self._rust_core)
        return PythonSystemInfoProvider()

    def get_backend_type(self) -> BackendType:
        """Get current backend type."""
        return BackendType.RUST if self.rust_available else BackendType.PYTHON

    def get_rust_info(self) -> RustInfo:
        """Get Rust core information."""
        if self.rust_available and self._rust_core is not None:
            try:
                version = self._rust_core.version_info()
                return RustInfo(available=True, version=version.model_dump())
            except (AttributeError, ValueError, TypeError) as e:
                return RustInfo(available=False, error=str(e))
        return RustInfo(available=False)
