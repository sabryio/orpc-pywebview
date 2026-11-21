"""Response models."""

from typing import Any

from pydantic import BaseModel, ConfigDict

from .enums import BackendType


class MessageResponse(BaseModel):
    """Response model for greeting messages."""

    message: str
    timestamp: str
    backend: BackendType
    count: int
    state: dict[str, Any] | None = None

    model_config = ConfigDict(use_enum_values=True)


class TextAnalysis(BaseModel):
    """Text analysis result."""

    characters: int
    words: int
    lines: int


class TextAnalysisResponse(BaseModel):
    """Response model for text analysis."""

    analysis: TextAnalysis
    backend: BackendType

    model_config = ConfigDict(use_enum_values=True)


class FibonacciResponse(BaseModel):
    """Response model for Fibonacci calculation."""

    result: int
    time_ms: float
    backend: BackendType

    model_config = ConfigDict(use_enum_values=True)


class Statistics(BaseModel):
    """Statistical calculation results."""

    count: int
    mean: float
    stdev: float


class StatisticsResponse(BaseModel):
    """Response model for statistics calculation."""

    stats: Statistics
    backend: BackendType

    model_config = ConfigDict(use_enum_values=True)


class SystemInfo(BaseModel):
    """System information."""

    os: str
    arch: str
    python_version: str | None = None


class RustInfo(BaseModel):
    """Rust core information."""

    available: bool
    version: dict[str, Any] | None = None
    error: str | None = None


class NotificationResponse(BaseModel):
    """Response model for notifications."""

    success: bool
