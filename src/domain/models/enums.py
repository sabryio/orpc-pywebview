"""Domain enumerations."""

from enum import Enum


class BackendType(str, Enum):
    """Backend implementation type."""
    RUST = "Rust 🦀"
    PYTHON = "Python 🐍"
