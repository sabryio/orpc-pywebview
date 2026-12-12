"""API controller for the frontend.

The React frontend calls this class through the oRPC-over-pywebview protocol
(frontend/src/rpc): the contract's snake_case procedure names map to these
methods 1:1 via the PywebviewLink. Input procedures receive the procedure
input as a single dict validated against the pydantic request models in
src/domain/models/requests.py; zero-input procedures take no argument at all.

The transport itself (subscriptions, readiness, cancellation, state pushes)
lives in the reusable `orpc_bridge` package; this class only adds the app's
own procedures on top of it.
"""

import webview

from orpc_bridge import Bridge, SubscriptionHub

from ..application.services import (
    MathService,
    MessageService,
    SystemService,
    TextAnalysisService,
)
from ..domain.models import NotificationResponse
from ..domain.models.requests import (
    AnalyzeTextRequest,
    FibonacciRequest,
    NotificationRequest,
    StatsRequest,
    validate,
)
from ..infrastructure.container import DependencyContainer
from .event_push import ClockPusher, CounterBroadcaster


class Api(Bridge):
    """Backend API exposed to the React frontend via pywebview."""

    def __init__(self, container: DependencyContainer, hub: SubscriptionHub | None = None):
        """Initialize API with dependency injection.

        Args:
            container: Dependency injection container
            hub: SubscriptionHub for oRPC streaming procedures and state pushes
        """
        super().__init__(hub)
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
        self._counter_stream = CounterBroadcaster(
            self.hub, lambda: self._message_service.current_count()
        )
        self._clock = ClockPusher(self.hub)
        self._window: webview.Window | None = None
        self.tray = None

    def attach_window(self, window: webview.Window) -> None:
        """Stores the main window, lets the hub push frames to it, and starts
        the server_time state push.

        Call once after webview.create_window(js_api=self).
        """
        self._window = window
        super().attach_window(window)
        self._clock.start()

    def get_message(self) -> dict:
        """Get a greeting message.

        Read-only: reports the current counter value without advancing it,
        so it is safe to call during frontend initialization.

        Returns:
            Dictionary with message and metadata
        """
        try:
            response = self._message_service.get_message()
            return response.model_dump()
        except Exception as e:
            print(f"Error in get_message: {e}")
            raise

    def increment_counter(self, payload: dict | None = None) -> dict:
        """Advance the click counter and stream the new value.

        Mutating counterpart to get_message: invoked by an explicit user
        action (the frontend counter button), never during initialization.
        Returns the new value together with the post-increment state
        snapshot so the UI can refresh its Rust state display in place.

        Returns:
            Dictionary with the new counter value, state, and backend
        """
        count = self._message_service.increment()
        self._counter_stream.broadcast(count)
        return {
            "count": count,
            "state": self._message_service.state(),
            "backend": self._container.get_backend_type().value,
        }

    def watch_counter(self, payload: dict | None = None) -> dict:
        """Open a subscription streaming the counter value on every change.

        Returns {"$orpc": "subscription", "id": id} — the link converts this into an
        AsyncIterator<number>. The current counter value is replayed as the
        first frame once readiness is confirmed; a new frame is published by
        CounterBroadcaster on every increment_counter() call.
        """
        return self._counter_stream.subscribe()

    def analyze_text(self, payload: dict | None = None) -> dict:
        """Analyze text and return statistics.

        Args:
            payload: {"text": <str>} procedure input

        Returns:
            Dictionary with analysis results
        """
        try:
            req = validate(AnalyzeTextRequest, payload)
            response = self._text_service.analyze_text(req.text)
            return response.model_dump()
        except Exception as e:
            print(f"Error in analyze_text: {e}")
            raise

    def calculate_fibonacci(self, payload: dict | None = None) -> dict:
        """Calculate nth Fibonacci number.

        Args:
            payload: {"n": <int>} procedure input

        Returns:
            Dictionary with result and timing
        """
        try:
            req = validate(FibonacciRequest, payload)
            response = self._math_service.calculate_fibonacci(req.n)
            return response.model_dump()
        except Exception as e:
            print(f"Error in calculate_fibonacci: {e}")
            raise

    def calculate_stats(self, payload: dict | None = None) -> dict:
        """Calculate statistics for a list of numbers.

        Args:
            payload: {"numbers": [<float>, ...]} procedure input

        Returns:
            Dictionary with statistical results
        """
        try:
            req = validate(StatsRequest, payload)
            response = self._math_service.calculate_statistics(req.numbers)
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

    def show_notification(self, payload: dict | None = None) -> dict:
        """Show a notification via the tray icon.

        Args:
            payload: {"message": <str>} procedure input

        Returns:
            Dictionary with the success status of the notification itself
        """
        req = validate(NotificationRequest, payload)
        print(f"Notification: {req.message}")

        # Report what actually happened. Without a tray icon there is no
        # notification surface at all, so the call did not succeed.
        success = False
        if self.tray is not None:
            try:
                self.tray.notify(req.message, "Hello World App")
                success = True
            except (AttributeError, RuntimeError) as e:
                print(f"Failed to show notification: {e}")

        return NotificationResponse(success=success).model_dump()

    def close_app(self):
        """Close the application."""
        if self._window is not None:
            self._window.destroy()
        else:
            webview.windows[0].destroy()
