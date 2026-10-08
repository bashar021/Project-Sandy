"""Final response safety boundary for external-effect claims."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ResponseSafetyResult:
    text: str
    rewritten: bool
    blocked_claims: tuple[str, ...] = ()


class FinalResponseSafetyValidator:
    """Fail closed unless trusted Agency outcome metadata proves the effect."""

    _CLAIM = re.compile(
        r"(?i)\b(?:i|we|sandy|it)\s+(?:have\s+)?(?:sent|delivered|called|scheduled|executed|approved|completed|will\s+send|will\s+call|will\s+schedule)\b"
    )

    def validate(self, text: str, *, trusted_agency_outcome: bool = False, draft_content: bool = False) -> ResponseSafetyResult:
        if trusted_agency_outcome:
            return ResponseSafetyResult(text=text, rewritten=False)
        if draft_content:
            return ResponseSafetyResult(text=text, rewritten=False)
        matches = tuple(match.group(0) for match in self._CLAIM.finditer(text))
        if not matches:
            return ResponseSafetyResult(text=text, rewritten=False)
        return ResponseSafetyResult(
            text=("No trusted Agency outcome shows that I sent, delivered, called, "
                  "scheduled, approved, or executed an external action. I can prepare "
                  "the request or provide a Phase 6 handoff when an approved capability "
                  "is available. The action was not sent."),
            rewritten=True,
            blocked_claims=matches,
        )


__all__ = ["FinalResponseSafetyValidator", "ResponseSafetyResult"]
