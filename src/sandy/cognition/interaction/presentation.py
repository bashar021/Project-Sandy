"""Phase 5 Stages 3–4 presentation and style resolution.

The resolver consumes existing Phase 4 context and Phase 3/4 personality
contracts. It produces a presentation plan only: it cannot change facts,
permissions, context evidence, or execute an action.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Mapping


class ContextFreshness(StrEnum):
    FRESH = "fresh"
    STALE = "stale"
    UNKNOWN = "unknown"


class AttentionState(StrEnum):
    AVAILABLE = "available"
    FOCUSED = "focused"
    MEETING = "meeting"
    TRAVELING = "traveling"
    UNKNOWN = "unknown"


class StyleSource(StrEnum):
    EXPLICIT = "explicit"
    INFERRED = "inferred"
    DEFAULT = "default"


@dataclass(frozen=True)
class ContextSignal:
    """Normalized presentation-relevant context, never an authority grant."""

    state: AttentionState = AttentionState.UNKNOWN
    freshness: ContextFreshness = ContextFreshness.UNKNOWN
    source_ids: tuple[str, ...] = ()
    sensitive: bool = False
    conflicts: tuple[str, ...] = ()

    @property
    def usable(self) -> bool:
        return self.freshness is ContextFreshness.FRESH and not self.conflicts


@dataclass(frozen=True)
class StyleProfile:
    """Provider-neutral style value used for presentation or a draft."""

    brevity: str = "normal"
    structure: str = "structured"
    formality: str = "neutral"
    tone: str = "warm"
    humor: str = "none"
    language: str = "en"
    sign_off: str | None = None
    source: StyleSource = StyleSource.DEFAULT
    confirmed: bool = False
    scope: str = "global"


@dataclass(frozen=True)
class StyleProposal:
    """An inferred preference awaiting user confirmation."""

    field: str
    value: str
    scope: str = "global"
    evidence_ids: tuple[str, ...] = ()
    confirmed: bool = False


@dataclass(frozen=True)
class PresentationPlan:
    response_mode: str
    brevity: str
    tone: str
    detail: str
    interrupt: bool
    disclose_context: bool
    uncertainty: bool
    explanation: str
    context: ContextSignal
    style: StyleProfile


def context_signal_from_snapshot(snapshot: Mapping[str, Any] | None) -> ContextSignal:
    """Read only normalized context fields; unknown fields are ignored safely."""
    data = dict(snapshot or {})
    raw_state = str(data.get("attention_state", data.get("state", "unknown"))).lower()
    raw_freshness = str(data.get("freshness", "unknown")).lower()
    state = AttentionState(raw_state) if raw_state in AttentionState._value2member_map_ else AttentionState.UNKNOWN
    freshness = ContextFreshness(raw_freshness) if raw_freshness in ContextFreshness._value2member_map_ else ContextFreshness.UNKNOWN
    sources = tuple(str(item) for item in data.get("source_ids", ()) if str(item).strip())
    conflicts = tuple(str(item) for item in data.get("conflicts", ()) if str(item).strip())
    return ContextSignal(
        state=state,
        freshness=freshness,
        source_ids=sources,
        sensitive=bool(data.get("sensitive", False)),
        conflicts=conflicts,
    )


class PresentationResolver:
    """Resolve safe presentation changes from existing context and preferences."""

    def resolve(
        self,
        *,
        response_mode: str = "normal",
        context: ContextSignal | None = None,
        preferences: Mapping[str, Any] | None = None,
        style: StyleProfile | None = None,
        interface: str = "text",
    ) -> PresentationPlan:
        context = context or ContextSignal()
        prefs = dict(preferences or {})
        base = style or StyleProfile(
            brevity=str(prefs.get("verbosity", "normal")),
            structure=str(prefs.get("formatting_preference", "structured")),
            formality="neutral",
            tone="warm",
            language=str(prefs.get("language", "en")),
            source=StyleSource.EXPLICIT if prefs.get("source") == "explicit" else StyleSource.DEFAULT,
            confirmed=prefs.get("source") == "explicit",
        )
        # PersonalityService stores the normalized values low/medium/high;
        # presentation contracts expose the user-facing modes short/normal/
        # detailed. Keep the translation here so persistence values never
        # leak into the presentation policy.
        brevity = {"low": "short", "medium": "normal", "high": "detailed"}.get(base.brevity, base.brevity)
        detail = "standard"
        interrupt = True
        explanation = "Default interaction presentation."
        explicit_mode = response_mode in {"short", "detailed", "silent", "draft", "proposal"}
        if response_mode == "short":
            brevity, detail = "short", "minimal"
        elif response_mode == "detailed":
            brevity, detail = "detailed", "deep"
        elif response_mode == "silent":
            interrupt = False

        # Context can change presentation only when evidence is fresh and
        # compatible. It cannot change permissions or factual conclusions.
        if not explicit_mode and context.usable and context.state in {AttentionState.MEETING, AttentionState.FOCUSED}:
            brevity, interrupt = "short", False
            explanation = "Fresh focus context suggests a brief, non-interruptive response."
        elif context.freshness is not ContextFreshness.FRESH:
            explanation = "Context is stale or unknown; no context-dependent presentation change was applied."
        elif context.conflicts:
            explanation = "Conflicting context was preserved; conservative presentation was used."

        disclose = not context.sensitive or interface in {"private", "text"}
        uncertainty = context.freshness is not ContextFreshness.FRESH or bool(context.conflicts)
        return PresentationPlan(
            response_mode=response_mode,
            brevity=brevity,
            tone=base.tone,
            detail=detail,
            interrupt=interrupt,
            disclose_context=disclose,
            uncertainty=uncertainty,
            explanation=explanation,
            context=context,
            style=base,
        )


class TrustedSituationAdapter:
    """Adapt Phase 4 CurrentSituationModel claims without recomputing them."""

    _MEETING_KEYS = {"meeting_state", "calendar_state", "event_state"}
    _FOCUS_KEYS = {"focus_state", "attention_state", "activity_state"}

    def adapt(self, situation: Any | None) -> ContextSignal:
        if situation is None:
            return ContextSignal()
        claims = getattr(situation, "claims", None)
        if claims is None and isinstance(situation, Mapping):
            claims = situation.get("claims", ())
        meeting = None
        focus = None
        freshness = ContextFreshness.UNKNOWN
        sources: list[str] = []
        conflicts: list[str] = []
        sensitive = False
        for claim in claims or ():
            data = claim if isinstance(claim, Mapping) else None
            subject = str(getattr(claim, "subject", None) if data is None else data.get("subject", ""))
            predicate = str(getattr(claim, "predicate", None) if data is None else data.get("predicate", ""))
            value = getattr(claim, "value", None) if data is None else data.get("value")
            status = str(getattr(claim, "status", "unknown") if data is None else data.get("status", "unknown"))
            supporting = getattr(claim, "supporting_observation_ids", ()) if data is None else data.get("supporting_observation_ids", ())
            conflict_ids = getattr(claim, "conflict_observation_ids", ()) if data is None else data.get("conflict_observation_ids", ())
            conflicts.extend(str(item) for item in conflict_ids)
            sources.extend(str(item) for item in supporting)
            if isinstance(value, Mapping):
                raw_freshness = str(value.get("freshness", "unknown")).lower()
                if raw_freshness in ContextFreshness._value2member_map_:
                    freshness = ContextFreshness(raw_freshness)
                value = value.get("state", value.get("value", "unknown"))
                sensitive = sensitive or bool(getattr(value, "sensitive", False))
            if predicate in self._MEETING_KEYS or subject in self._MEETING_KEYS:
                meeting = str(value).lower()
            if predicate in self._FOCUS_KEYS or subject in self._FOCUS_KEYS:
                focus = str(value).lower()
            if status == "conflicted":
                conflicts.append(f"{subject}:{predicate}")
        state = AttentionState.UNKNOWN
        if meeting == "active":
            state = AttentionState.MEETING
        elif focus in {"focused", "busy"}:
            state = AttentionState.FOCUSED
        elif focus == "available":
            state = AttentionState.AVAILABLE
        if conflicts:
            freshness = ContextFreshness.UNKNOWN if freshness is ContextFreshness.UNKNOWN else freshness
        return ContextSignal(
            state=state,
            freshness=freshness,
            source_ids=tuple(dict.fromkeys(sources)),
            sensitive=sensitive,
            conflicts=tuple(dict.fromkeys(conflicts)),
        )


__all__ = [
    "AttentionState",
    "ContextFreshness",
    "ContextSignal",
    "PresentationPlan",
    "PresentationResolver",
    "StyleProfile",
    "StyleProposal",
    "StyleSource",
    "context_signal_from_snapshot",
    "TrustedSituationAdapter",
]
