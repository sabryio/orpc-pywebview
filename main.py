"""Hello World Desktop App with React + TypeScript + Rust Core.

Clean Architecture implementation:
- Domain Layer: Pydantic models and interfaces (src/domain)
- Application Layer: Use cases and services (src/application)
- Infrastructure Layer: Rust/Python implementations (src/infrastructure)
- Presentation Layer: API controllers (src/presentation)
"""

import os
import sys

# Fix Unicode output on Windows (cp1252 can't encode emoji/checkmarks)
for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if _reconfigure is not None:
        _reconfigure(encoding="utf-8", errors="replace")

from pathlib import Path

import webview

from orpc_bridge import SubscriptionHub
from src.infrastructure.container import DependencyContainer
from src.infrastructure.ui import create_tray_icon
from src.presentation import Api


def main() -> None:
    """Main entry point."""
    print("=" * 60)
    print("Hello World Desktop App")
    print("React + TypeScript + Python + Rust (PyO3)")
    print("Clean Architecture with Pydantic")
    print("=" * 60)

    # Initialize dependency container
    container = DependencyContainer()

    if container.rust_available:
        print("[RUST] Performance mode: ENABLED")
        print("   Using compiled Rust extensions")
    else:
        print("[PYTHON] Performance mode: DISABLED")
        print("   Using pure Python (build Rust core for speed)")
    print()

    # Create API instance with the oRPC subscription hub wired in.
    # The keyword arguments are the package defaults, written out so the wiring
    # is visible here: keep them in sync with orpc_bridge.hub.DEFAULT_READY_TIMEOUT
    # (10.0 s) and DEFAULT_MAX_PENDING (1024 frames).
    hub = SubscriptionHub(ready_timeout=10.0, max_pending=1024)
    api = Api(container, hub)

    # Create tray icon
    create_tray_icon(api, container.rust_available)

    # Check if we have the built React frontend
    dist_path = Path(__file__).parent / "dist" / "index.html"

    if dist_path.exists():
        print(f"[OK] Using React frontend from: {dist_path.parent}")
        print("Creating window...")

        _window = webview.create_window(
            "Hello World Desktop App",
            url=str(dist_path),
            js_api=api,
            width=900,
            height=750,
            resizable=True,
            frameless=False,
        )
        if _window is None:
            raise SystemExit("Failed to create window")
        api.attach_window(_window)
    else:
        print("[ERROR] React frontend not found!")
        print("   Build it with: task build:frontend")
        print("   Or run: task build to build everything")
        print()
        print("Exiting...")
        return

    print("Starting webview...")
    # DevTools and verbose webview logging are opt-in, so a packaged build does
    # not ship them. `task dev` sets APP_DEBUG=1; `task run` and the built
    # executable do not.
    debug = os.environ.get("APP_DEBUG", "").strip().lower() in {"1", "true", "yes", "on"}
    icon_path = Path(__file__).parent / "icon.ico"
    if icon_path.exists():
        webview.start(debug=debug, icon=str(icon_path))
    else:
        webview.start(debug=debug)
    print("Application closed.")


if __name__ == "__main__":
    main()
