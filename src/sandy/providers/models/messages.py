"""Normalized, provider-independent model message types."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .errors import ModelError


class ModelRole(str, Enum):
    """Provider-independent chat roles."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


_ROLE_ALIASES = {
    "system": ModelRole.SYSTEM,
    "user": ModelRole.USER,
    "assistant": ModelRole.ASSISTANT,
    "tool": ModelRole.TOOL,
}


def normalize_role(role: str | ModelRole) -> ModelRole:
    if isinstance(role, ModelRole):
        return role
    if not isinstance(role, str):
        raise ModelError(f"Invalid model role type: {type(role)!r}")
    key = role.strip().lower()
    if key not in _ROLE_ALIASES:
        raise ModelError(
            f"Invalid model role: {role!r}. "
            f"Supported: {', '.join(sorted(_ROLE_ALIASES))}"
        )
    return _ROLE_ALIASES[key]


@dataclass(frozen=True)
class ModelMessage:
    """Provider-independent chat message passed to a model."""

    role: ModelRole
    content: str

    def __init__(self, role: str | ModelRole, content: str) -> None:
        object.__setattr__(self, "role", normalize_role(role))
        if not isinstance(content, str):
            raise ModelError("Model message content must be a string")
        object.__setattr__(self, "content", content)

    def to_dict(self) -> dict[str, str]:
        return {"role": self.role.value, "content": self.content}
