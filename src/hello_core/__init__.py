"""Hello Core - Type-safe Rust extension library.

This package provides high-performance operations implemented in Rust,
with type-safe Python wrappers and full IDE support.
"""

try:
    # Try to import from the Rust extension in this package
    from . import _native
    
    # Re-export for convenience
    __all__ = ["_native"]
    
except ImportError:
    # Rust module not built
    _native = None
    __all__ = []

__version__ = "0.1.0"
