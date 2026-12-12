"""System tray icon implementation."""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING

import webview
from PIL import Image, ImageDraw

if TYPE_CHECKING:
    from ...presentation.api import Api, TrayIcon


def create_tray_icon(api: Api, rust_available: bool) -> None:
    """Create a system tray icon.

    Args:
        api: API instance to attach the tray icon to
        rust_available: Whether Rust backend is available
    """
    try:
        import pystray

        # Create icon with Rust indicator
        color = (52, 152, 219, 255) if rust_available else (150, 150, 150, 255)
        icon_image = Image.new("RGBA", (64, 64), color=color)
        draw = ImageDraw.Draw(icon_image)
        draw.ellipse([16, 16, 48, 48], fill=(255, 255, 255, 255))

        def on_open(icon: TrayIcon, item: object) -> None:
            """Show the main window."""
            if webview.windows:
                webview.windows[0].show()

        def on_quit(icon: TrayIcon, item: object) -> None:
            """Quit the application."""
            icon.stop()
            if webview.windows:
                webview.windows[0].destroy()

        menu = pystray.Menu(
            pystray.MenuItem("Open", on_open, default=True),
            pystray.MenuItem("Quit", on_quit),
        )

        title = "Hello World (Rust)" if rust_available else "Hello World (Python)"
        icon = pystray.Icon("hello_world", icon_image, title, menu)

        api.tray = icon
        threading.Thread(target=icon.run, daemon=True).start()
        print(f"[OK] Tray icon created: {title}")

    except (ImportError, OSError, RuntimeError) as e:
        print(f"[ERROR] Failed to create tray icon: {e}")
        api.tray = None
