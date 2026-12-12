"""Request models.

Mirrors frontend/src/rpc/contract.ts input schemas. The oRPC link delivers
each procedure input as a single dict; the Api controller validates it with
these pydantic models before delegating to the application services.
"""

from typing import TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class Wire(BaseModel):
    """Base model for procedure inputs."""

    model_config = ConfigDict(populate_by_name=True)


TWire = TypeVar("TWire", bound=Wire)


def validate(model: type[TWire], payload: object) -> TWire:
    """Validates or raises a one-line ValueError.

    ``payload`` is whatever the page sent: the link hands the procedure input
    through untouched, so the model is what decides whether it is usable.
    """
    try:
        return model.model_validate(payload or {})
    except ValidationError as error:
        parts = [
            f"{'.'.join(str(loc) for loc in item['loc'])}: {item['msg']}" for item in error.errors()
        ]
        raise ValueError("; ".join(parts)) from error


# ─── Inputs ───────────────────────────────────────────────────────────────────


class AnalyzeTextRequest(Wire):
    text: str


class FibonacciRequest(Wire):
    n: int = Field(ge=0)


class StatsRequest(Wire):
    numbers: list[float]


class NotificationRequest(Wire):
    message: str
