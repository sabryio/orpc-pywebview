"""Repository interfaces."""

from abc import ABC, abstractmethod
from typing import Any

from ..models.responses import Statistics, SystemInfo, TextAnalysis


class ICounterRepository(ABC):
    """Interface for counter operations."""

    @abstractmethod
    def increment(self) -> int:
        """Increment counter and return new value."""

    @abstractmethod
    def get_count(self) -> int:
        """Read the current counter value without mutating it."""

    @abstractmethod
    def get_state(self) -> dict[str, Any] | None:
        """Get current state."""


class ITextAnalyzer(ABC):
    """Interface for text analysis operations."""

    @abstractmethod
    def analyze(self, text: str) -> TextAnalysis:
        """Analyze text and return statistics."""


class IMathCalculator(ABC):
    """Interface for mathematical calculations."""

    @abstractmethod
    def fibonacci(self, n: int) -> int:
        """Calculate nth Fibonacci number."""

    @abstractmethod
    def calculate_stats(self, numbers: list[float]) -> Statistics:
        """Calculate statistics for a list of numbers."""


class ISystemInfoProvider(ABC):
    """Interface for system information."""

    @abstractmethod
    def get_system_info(self) -> SystemInfo:
        """Get system information."""
