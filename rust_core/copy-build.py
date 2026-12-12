#!/usr/bin/env python3
"""Copy built Rust library to the Python package directory."""

import shutil
import sys
from pathlib import Path


def main() -> int:
    """Copy the built Rust library (.dll/.so) to src/hello_core/ as _native.pyd/.so."""
    script_dir = Path(__file__).parent
    target_release = script_dir / "target" / "release"
    dest_dir = script_dir.parent / "src" / "hello_core"

    # Look for the built library (named _native by Cargo.toml [lib] name)
    for candidate in [
        "_native.pyd",
        "_native.dll",
        "_native.so",
        "lib_native.so",
        "lib_native.dylib",
    ]:
        lib_path = target_release / candidate
        if lib_path.exists():
            break
    else:
        print(
            "⚠ Warning: No _native library found in target/release",
            file=sys.stderr,
        )
        return 1

    # Ensure destination directory exists
    dest_dir.mkdir(parents=True, exist_ok=True)

    # Python imports the module as `_native`, so the copied file has to carry
    # exactly that name: `.pyd` on Windows, `.so` on Linux and macOS. Copying
    # Cargo's `lib_native.so` verbatim leaves the Rust core silently unused,
    # because `from . import _native` cannot find it.
    dest_name = "_native.pyd" if lib_path.suffix == ".dll" else "_native.so"

    dest_path = dest_dir / dest_name

    try:
        shutil.copy2(lib_path, dest_path)
        print(f"✓ Copied to: {dest_path}")
        return 0
    except OSError as e:
        print(f"✗ Failed to copy: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
