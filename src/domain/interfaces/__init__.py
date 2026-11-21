"""Domain interfaces (repository contracts)."""

from .repositories import (
    ICounterRepository,
    IMathCalculator,
    ISystemInfoProvider,
    ITextAnalyzer,
)

__all__ = [
    "ICounterRepository",
    "IMathCalculator",
    "ISystemInfoProvider",
    "ITextAnalyzer",
]
