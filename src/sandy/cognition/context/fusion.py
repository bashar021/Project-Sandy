"""Deterministic Phase 4 evidence fusion.

Fusion combines normalized observations only. It does not infer intent,
attendance, execute actions, or ask a language model to invent confidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from .observations import Observation, SituationClaim


@dataclass(frozen=True)
class FusionResult:
    scope: str
    derived_at: str
    claims: tuple[SituationClaim, ...]


class FusionService:
    def __init__(self, *, freshness_seconds: int = 900) -> None:
        if freshness_seconds <= 0:
            raise ValueError("freshness_seconds must be positive")
        self.freshness_seconds = freshness_seconds

    def fuse(self, observations: list[Observation], *, scope: str, now: str | None = None) -> FusionResult:
        moment = _parse(now) if now else datetime.now(timezone.utc)
        usable = [item for item in observations if item.scope == scope and self._usable(item, moment)]
        grouped: dict[tuple[str, str], list[Observation]] = {}
        for item in usable:
            grouped.setdefault((item.subject, item.predicate), []).append(item)
        claims: list[SituationClaim] = []
        for (subject, predicate), items in grouped.items():
            items.sort(key=lambda item: (_parse(item.observed_at), _parse(item.received_at), item.observation_id), reverse=True)
            current = items[0]
            conflicts = [item for item in items[1:] if item.value != current.value]
            supporting = [item for item in items if item.value == current.value]
            independent_sources = {item.source_id for item in supporting}
            confidence = current.confidence
            confidence = min(1.0, confidence + max(0, len(independent_sources) - 1) * 0.1)
            confidence = max(0.0, confidence - len(conflicts) * 0.15)
            status = "conflicted" if conflicts else "current"
            claims.append(SituationClaim(
                subject=subject, predicate=predicate, value=current.value,
                confidence=confidence, status=status, valid_at=current.observed_at,
                supporting_observation_ids=tuple(item.observation_id for item in supporting),
                conflict_observation_ids=tuple(item.observation_id for item in conflicts),
            ))
        claims.sort(key=lambda item: (item.subject, item.predicate))
        return FusionResult(scope=scope, derived_at=_iso(moment), claims=tuple(claims))

    def _usable(self, observation: Observation, now: datetime) -> bool:
        observed = _parse(observation.observed_at)
        if observed > now:
            return False
        if observation.expires_at and _parse(observation.expires_at) <= now:
            return False
        return (now - observed).total_seconds() <= self.freshness_seconds


def _parse(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("fusion timestamp must include timezone")
    return parsed.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()
