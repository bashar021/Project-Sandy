"""Phase 5 preference lifecycle over the existing PersonalityService authority."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PreferenceProposal:
    field: str
    value: str
    scope: str
    source: str = "explicit"
    confirmed: bool = False


class PreferenceLifecycleService:
    """Handles proposal/confirmation; PersonalityService owns durable storage."""

    _PREFERENCE = re.compile(
        r"(?i)^\s*(?:i\s+)?(?:always\s+)?prefer\s+(?P<value>.+?)\s+(?:answers?|responses?|emails?|messages?)\s*$"
    )
    _TONE = re.compile(r"(?i)\b(?:use|keep)\s+(?P<value>formal|professional|friendly|casual)\s+(?:tone|style)\b")
    _BULLET_STYLE = re.compile(
        r"(?i)\b(?:answer|respond|reply)\b.*?\b(?:concise|brief|short)\s+bullets?\b"
    )

    def __init__(self, personality_service: Any) -> None:
        self.personality = personality_service
        self._pending: dict[str, PreferenceProposal] = {}

    def propose(self, conversation_id: str, text: str) -> PreferenceProposal | None:
        match = self._PREFERENCE.search(text) or self._TONE.search(text)
        if match is None and self._BULLET_STYLE.search(text):
            value = "concise"
            proposal = PreferenceProposal("verbosity", value, "global")
            self._pending[conversation_id] = proposal
            return proposal
        if not match:
            return None
        value = match.group("value").strip()
        field = "verbosity" if "answer" in text.lower() or "response" in text.lower() else "formality"
        if field == "verbosity":
            value = value.split()[0]
        scope = "work_messages" if "work" in text.lower() else "global"
        proposal = PreferenceProposal(field, value, scope)
        self._pending[conversation_id] = proposal
        return proposal

    def confirm(self, conversation_id: str, confirmed: bool) -> Any | None:
        proposal = self._pending.pop(conversation_id, None)
        if proposal is None or not confirmed:
            return None
        return self._store_explicit(proposal.field, proposal.value)

    def correct(self, *, field: str, value: str) -> Any:
        return self._store_explicit(field, value)

    def reset(self, scope: str = "global") -> Any:
        if scope in {"global", "communication_style"}:
            return self.personality.reset_interaction_preferences()
        if scope == "work_messages":
            return self.personality.update_personality(formality="neutral")
        raise ValueError(f"unsupported preference reset scope: {scope}")

    def _store_explicit(self, field: str, value: str) -> Any:
        """Persist each preference in the authority that owns its schema."""
        if field == "formality":
            return self.personality.update_personality(formality=value)
        return self.personality.set_interaction_preference(**{field: value, "source": "explicit"})

    def resolve(self, *, current: dict[str, str] | None = None, durable: Any | None = None, inferred: dict[str, str] | None = None) -> dict[str, Any]:
        result = dict(inferred or {})
        if durable is not None:
            result.update({"verbosity": durable.verbosity, "response_style": durable.response_style,
                           "formatting_preference": durable.formatting_preference,
                           "source": durable.source})
        if hasattr(self.personality, "get_personality"):
            result.setdefault("formality", self.personality.get_personality().formality)
        result.update(current or {})
        return result


__all__ = ["PreferenceLifecycleService", "PreferenceProposal"]
