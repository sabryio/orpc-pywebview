"""Type-safe wrapper for the Rust hello_core module.

This module provides strongly-typed interfaces to the Rust extension,
parsing JSON strings into Pydantic models automatically.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from pydantic import BaseModel

if TYPE_CHECKING:
    # The stub in `src/hello_core/__init__.pyi` already describes the compiled
    # module function by function; it is the one place that shape is written
    # down, so this wrapper reuses it instead of restating it.
    from src.hello_core import _native as NativeCore


class StateData(BaseModel):
    """Application state managed by Rust."""

    counter: int
    messages_sent: int
    start_time: str


class TextAnalysisData(BaseModel):
    """Text analysis results from Rust."""

    characters: int
    words: int
    lines: int
    unique_words: int
    avg_word_length: float


class StatisticsData(BaseModel):
    """Statistical analysis results from Rust."""

    count: int
    sum: float
    mean: float
    std_dev: float
    min: float
    max: float


class SystemInfoData(BaseModel):
    """System information from Rust."""

    os: str
    arch: str
    timestamp: str
    rust_version: str


class VersionInfoData(BaseModel):
    """Rust core version information."""

    version: str
    rust_edition: str
    pyo3_version: str
    features: list[str]


class RustCore:
    """Type-safe wrapper for hello_core Rust module.

    This class provides Pydantic-validated interfaces to all Rust functions,
    automatically parsing JSON strings into typed models.

    Example:
        >>> rust = RustCore()
        >>> rust.init_state()
        >>> state = rust.get_state()
        >>> print(state.counter)
        0
    """

    def __init__(self) -> None:
        """Initialize the Rust core wrapper.

        Raises:
            ImportError: If hello_core module is not available.
        """
        try:
            from src.hello_core import _native

            if _native is None:
                raise ImportError("Rust core module '_native' is None")
            self._core: type[NativeCore] = _native
        except ImportError as e:
            raise ImportError(
                "Rust core module '_native' not found. Build it with: task build:rust"
            ) from e

    # === State Management ===

    def init_state(self) -> StateData:
        """Initialize application state.

        Returns:
            Initial state data.
        """
        result = self._core.init_state()
        return StateData(**json.loads(result))

    def get_state(self) -> StateData | None:
        """Get current state.

        Returns:
            Current state data, or None if not initialized.
        """
        result = self._core.get_state()
        data = json.loads(result)
        if not data:
            return None
        return StateData(**data)

    def increment_counter(self) -> int:
        """Increment counter and return new value.

        Returns:
            New counter value.

        Raises:
            ValueError: If state not initialized.
        """
        return self._core.increment_counter()

    # === String Processing ===

    def format_message(self, name: str, count: int) -> str:
        """Generate formatted greeting message.

        Args:
            name: Name to greet.
            count: Click count.

        Returns:
            Formatted message string.
        """
        return self._core.format_message(name, count)

    def analyze_text(self, text: str) -> TextAnalysisData:
        """Analyze text and return statistics.

        Args:
            text: Text to analyze.

        Returns:
            Analysis results.
        """
        result = self._core.analyze_text(text)
        return TextAnalysisData(**json.loads(result))

    def batch_uppercase(self, strings: list[str]) -> list[str]:
        """Convert strings to uppercase in batch.

        Args:
            strings: List of strings.

        Returns:
            List of uppercase strings.
        """
        return self._core.batch_uppercase(strings)

    # === JSON Operations ===

    def parse_json(self, json_str: str) -> dict[str, object]:
        """Parse and validate JSON.

        Args:
            json_str: JSON string.

        Returns:
            Parsed JSON as dictionary.

        Raises:
            ValueError: If JSON is invalid.
        """
        result = self._core.parse_json(json_str)
        return json.loads(result)

    # === Mathematical Operations ===

    def calculate_stats(self, numbers: list[float]) -> StatisticsData:
        """Calculate statistics for numbers.

        Args:
            numbers: List of numbers.

        Returns:
            Statistical analysis.

        Raises:
            ValueError: If list is empty.
        """
        result = self._core.calculate_stats(numbers)
        return StatisticsData(**json.loads(result))

    def fibonacci(self, n: int) -> int:
        """Calculate nth Fibonacci number.

        Args:
            n: Position in sequence (0-indexed, max 93).

        Returns:
            Fibonacci number.

        Raises:
            ValueError: If n > 93.
        """
        return self._core.fibonacci(n)

    def simple_hash(self, text: str) -> int:
        """Calculate simple hash of string.

        Args:
            text: String to hash.

        Returns:
            64-bit hash value.
        """
        return self._core.simple_hash(text)

    # === System Utilities ===

    def get_system_info(self) -> SystemInfoData:
        """Get system information.

        Returns:
            System information.
        """
        result = self._core.get_system_info()
        return SystemInfoData(**json.loads(result))

    def version_info(self) -> VersionInfoData:
        """Get library version information.

        Returns:
            Version information.
        """
        result = self._core.version_info()
        return VersionInfoData(**json.loads(result))


# Convenience singleton instance
_rust_core_instance: RustCore | None = None


def get_rust_core() -> RustCore:
    """Get singleton RustCore instance.

    Returns:
        Shared RustCore instance.

    Raises:
        ImportError: If Rust core is not available.
    """
    global _rust_core_instance
    if _rust_core_instance is None:
        _rust_core_instance = RustCore()
    return _rust_core_instance
