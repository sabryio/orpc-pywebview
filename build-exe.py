#!/usr/bin/env python3
"""Build standalone executable with PyInstaller."""

import os
import subprocess
import sys
from pathlib import Path

# Fix Unicode output on Windows (cp1252 can't encode the emoji below)
for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if _reconfigure is not None:
        _reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    """Build a standalone .exe using PyInstaller."""
    project_root = Path(__file__).parent
    app_name = "hello-world"
    dist_dir = project_root / "dist"

    if not (dist_dir / "index.html").exists():
        print("✗ Frontend not built. Run: task build:frontend", file=sys.stderr)
        return 1

    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        app_name,
        "--distpath",
        str(project_root),
        "--add-data",
        # PyInstaller splits --add-data on os.pathsep: ';' on Windows, ':' elsewhere.
        f"{dist_dir}{os.pathsep}dist",
        "--collect-all",
        "webview",
        "--collect-all",
        "pythonnet",
        "--hidden-import",
        "pystray",
    ]

    # Add icon if available
    icon_path = project_root / "icon.ico"
    if icon_path.exists():
        args.extend(["--icon", str(icon_path)])
    else:
        print("⚠ No icon.ico found, building without custom icon")

    args.append("main.py")

    print("📦 Building Standalone Executable")
    result = subprocess.run(args, check=False, cwd=str(project_root))

    if result.returncode == 0:
        exe_path = project_root / f"{app_name}.exe"
        print(f"✓ Built: {exe_path}")
    else:
        print(f"✗ PyInstaller failed with exit code {result.returncode}", file=sys.stderr)

    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
