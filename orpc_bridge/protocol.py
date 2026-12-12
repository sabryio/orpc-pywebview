"""Wire protocol shared by the Python bridge and the JavaScript link.

Nothing in this module knows about pywebview, a window, or an application. It
only defines the shapes that travel over the shared state channel:

    descriptor   {"$orpc": "subscription", "id": "<sub_id>"}   procedure result
    envelope     {"id": "<sub_id>", "seq": <int>, "frame": <frame>}
    frame        {"event": "message", "data": <any>}
                 {"event": "error",   "data": "<message>"}
                 {"event": "close"}

`seq` exists for a reason worth stating: pywebview skips the JavaScript update
when a state key is assigned a value equal to the one it already holds
(`webview/state.py`, `_set_state_value`). A stream that yields the same payload
twice in a row would therefore lose the second frame. Every envelope carries a
monotonic sequence number, so two envelopes are never equal.
"""

from __future__ import annotations

from typing import Any, Final

#: Key in a procedure's return value that marks it as a subscription. Namespaced
#: so a procedure can never be mistaken for a stream because its own payload
#: happens to contain a marker key.
SUB_DESCRIPTOR: Final = "$orpc"

#: Value of :data:`SUB_DESCRIPTOR` that marks a subscription.
SUB_DESCRIPTOR_KIND: Final = "subscription"

#: Key holding the subscription id inside a descriptor.
SUB_ID_KEY: Final = "id"

#: Marker used by the first version of this protocol. Kept so the JavaScript
#: link can still recognise descriptors from un-upgraded Python code.
LEGACY_SUB_DESCRIPTOR: Final = "__sub__"

#: `window.state` key carrying frame envelopes from Python to JavaScript.
FRAME_STATE_KEY: Final = "orpc_frame"

#: Envelope field holding the per-subscription frame counter.
SEQ_KEY: Final = "seq"

EVENT_MESSAGE: Final = "message"
EVENT_ERROR: Final = "error"
EVENT_CLOSE: Final = "close"


def frame_message(data: Any) -> dict[str, Any]:
    """Builds a frame carrying one yielded value."""
    return {"event": EVENT_MESSAGE, "data": data}


def frame_error(message: str) -> dict[str, Any]:
    """Builds a frame reporting a stream failure."""
    return {"event": EVENT_ERROR, "data": message}


def frame_close() -> dict[str, Any]:
    """Builds a frame reporting normal stream completion."""
    return {"event": EVENT_CLOSE}


def envelope(sub_id: str, seq: int, frame: dict[str, Any]) -> dict[str, Any]:
    """Wraps a frame in the envelope the link routes by subscription id."""
    return {"id": sub_id, SEQ_KEY: seq, "frame": frame}


def subscription_descriptor(sub_id: str) -> dict[str, Any]:
    """Builds the value a streaming procedure returns to the link."""
    return {SUB_DESCRIPTOR: SUB_DESCRIPTOR_KIND, SUB_ID_KEY: sub_id}


def is_descriptor(value: Any) -> bool:
    """True when a procedure result is a subscription descriptor."""
    return (
        isinstance(value, dict)
        and value.get(SUB_DESCRIPTOR) == SUB_DESCRIPTOR_KIND
        and isinstance(value.get(SUB_ID_KEY), str)
    )
