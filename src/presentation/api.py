"""API controller for the frontend."""

import webview

from ..application.services import (
    MathService,
    MessageService,
    SystemService,
    TextAnalysisService,
)
from ..domain.models import NotificationResponse
from ..infrastructure.container import DependencyContainer


class Api:
    """Backend API exposed to the React frontend via pywebview."""

    def __init__(self, container: DependencyContainer):
        """Initialize API with dependency injection.

        Args:
            container: Dependency injection container
        """
        self._container = container
        self._message_service = MessageService(
            container.get_counter_repository(), container.get_backend_type()
        )
        self._text_service = TextAnalysisService(
            container.get_text_analyzer(), container.get_backend_type()
        )
        self._math_service = MathService(
            container.get_math_calculator(), container.get_backend_type()
        )
        self._system_service = SystemService(container.get_system_info_provider())
        self.tray = None

    def get_message(self) -> dict:
        """Get a greeting message.

        Returns:
            Dictionary with message and metadata
        """
        try:
            response = self._message_service.get_message()
            # Push counter to frontend via pywebview.state for reactive updates
            if webview.windows:
                webview.windows[0].state["counter"] = response.count
            return response.model_dump()
        except Exception as e:
            print(f"Error in get_message: {e}")
            raise

    def analyze_text(self, text: str) -> dict:
        """Analyze text and return statistics.

        Args:
            text: Text to analyze

        Returns:
            Dictionary with analysis results
        """
        try:
            response = self._text_service.analyze_text(text)
            return response.model_dump()
        except Exception as e:
            print(f"Error in analyze_text: {e}")
            raise

    def calculate_fibonacci(self, n: int) -> dict:
        """Calculate nth Fibonacci number.

        Args:
            n: Position in Fibonacci sequence

        Returns:
            Dictionary with result and timing
        """
        try:
            response = self._math_service.calculate_fibonacci(n)
            return response.model_dump()
        except Exception as e:
            print(f"Error in calculate_fibonacci: {e}")
            raise

    def calculate_stats(self, numbers: list[float]) -> dict:
        """Calculate statistics for a list of numbers.

        Args:
            numbers: List of numbers to analyze

        Returns:
            Dictionary with statistical results
        """
        try:
            response = self._math_service.calculate_statistics(numbers)
            return response.model_dump()
        except Exception as e:
            print(f"Error in calculate_stats: {e}")
            raise

    def get_system_info(self) -> dict:
        """Get system information.

        Returns:
            Dictionary with system details
        """
        try:
            response = self._system_service.get_system_info()
            return response.model_dump()
        except Exception as e:
            print(f"Error in get_system_info: {e}")
            raise

    def get_rust_info(self) -> dict:
        """Get Rust core information.

        Returns:
            Dictionary with Rust availability and version
        """
        try:
            response = self._container.get_rust_info()
            return response.model_dump()
        except Exception as e:
            print(f"Error in get_rust_info: {e}")
            raise

    def show_notification(self, message: str) -> dict:
        """Show a notification via the tray icon.

        Args:
            message: Notification message

        Returns:
            Dictionary with success status
        """
        print(f"Notification: {message}")
        if self.tray:
            try:
                self.tray.notify(message, "Hello World App")
            except (AttributeError, RuntimeError) as e:
                print(f"Failed to show notification: {e}")

        response = NotificationResponse(success=True)
        return response.model_dump()

    def close_app(self):
        """Close the application."""
        webview.windows[0].destroy()
