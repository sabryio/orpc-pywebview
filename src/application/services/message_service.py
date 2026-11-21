"""Message service for handling greeting messages."""

from datetime import UTC, datetime

from ...domain.interfaces import ICounterRepository
from ...domain.models import BackendType, MessageResponse


class MessageService:
    """Service for handling greeting messages."""

    def __init__(self, counter_repo: ICounterRepository, backend_type: BackendType):
        self._counter_repo = counter_repo
        self._backend_type = backend_type

    def get_message(self, name: str = "World") -> MessageResponse:
        """Generate greeting message with counter.

        Args:
            name: Name to greet

        Returns:
            MessageResponse with greeting and metadata
        """
        count = self._counter_repo.increment()
        state = self._counter_repo.get_state()

        # Format message based on backend
        if self._backend_type == BackendType.RUST:
            # Rust formats its own message
            try:
                from src.hello_core import _native

                message = _native.format_message(name, count)
            except (ImportError, AttributeError, ValueError):
                message = f"🚀 Hello, {name}! You've clicked {count} times."
        else:
            message = f"🚀 Hello, {name}! You've clicked {count} times."

        return MessageResponse(
            message=message,
            timestamp=datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M:%S"),
            backend=self._backend_type,
            count=count,
            state=state,
        )
