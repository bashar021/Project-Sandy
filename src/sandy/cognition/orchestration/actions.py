"""Controlled Agency candidates — never executable by themselves (Stage 2H/8)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ActionCandidate:
    """
    Provider-neutral action proposal.

    A candidate is NOT an execution authorization.
    It must pass through Agency + Security (+ approval when required).
    """

    capability_id: str
    action_type: str
    description: str
    parameters: dict[str, Any] = field(default_factory=dict)
    request_id: str | None = None
    conversation_id: str | None = None
    reason: str = ""
    purpose: str = ""
    expected_outcome: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.capability_id, str) or not self.capability_id.strip():
            raise ValueError("capability_id must be non-empty")
        if not isinstance(self.action_type, str) or not self.action_type.strip():
            raise ValueError("action_type must be non-empty")
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("description must be non-empty")
        object.__setattr__(self, "capability_id", self.capability_id.strip())
        object.__setattr__(self, "action_type", self.action_type.strip())
        object.__setattr__(self, "description", self.description.strip())
        object.__setattr__(self, "parameters", dict(self.parameters or {}))
        object.__setattr__(self, "reason", str(self.reason or ""))
        object.__setattr__(self, "purpose", str(self.purpose or ""))
        object.__setattr__(self, "expected_outcome", str(self.expected_outcome or ""))
