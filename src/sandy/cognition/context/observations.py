"""Phase 4 current-world observations and temporary context state.

This module stores evidence supplied by real context sources. It deliberately
does not invent observations, persist durable personal memory, grant authority,
or execute actions.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState


class ContextObservationError(ValueError):
    """Raised when an observation or context operation is invalid."""


def _parse_time(value: str, label: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ContextObservationError(f"{label} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ContextObservationError(f"{label} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise ContextObservationError(f"{label} must include a timezone")
    return parsed.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _now() -> str:
    return _iso(datetime.now(timezone.utc))


def _json(value: Any) -> str:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"))
    except (TypeError, ValueError) as exc:
        raise ContextObservationError("value must be JSON serializable") from exc


@dataclass(frozen=True)
class ContextSource:
    source_id: str
    source_kind: str
    scope: str
    trust_profile: str = "untrusted"
    enabled: bool = True
    metadata: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if not self.source_id.strip() or not self.source_kind.strip():
            raise ContextObservationError("source_id and source_kind are required")
        if not self.scope.strip():
            raise ContextObservationError("source scope is required")
        if self.metadata is not None:
            _json(self.metadata)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Observation:
    observation_id: str
    source_id: str
    subject: str
    predicate: str
    value: Any
    observed_at: str
    received_at: str
    scope: str
    confidence: float
    expires_at: str | None = None
    provenance: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if not self.observation_id.strip() or not self.source_id.strip():
            raise ContextObservationError("observation_id and source_id are required")
        if not self.subject.strip() or not self.predicate.strip():
            raise ContextObservationError("subject and predicate are required")
        _parse_time(self.observed_at, "observed_at")
        received = _parse_time(self.received_at, "received_at")
        if self.expires_at is not None:
            expiry = _parse_time(self.expires_at, "expires_at")
            if expiry <= received:
                raise ContextObservationError("expires_at must be after received_at")
        if not 0.0 <= self.confidence <= 1.0:
            raise ContextObservationError("confidence must be between 0 and 1")
        if not self.scope.strip():
            raise ContextObservationError("observation scope is required")
        _json(self.value)
        if self.provenance is not None:
            _json(self.provenance)

    @property
    def key(self) -> tuple[str, str, str]:
        return self.scope, self.subject, self.predicate

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SituationClaim:
    subject: str
    predicate: str
    value: Any
    confidence: float
    status: str
    valid_at: str
    supporting_observation_ids: tuple[str, ...]
    conflict_observation_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["supporting_observation_ids"] = list(self.supporting_observation_ids)
        result["conflict_observation_ids"] = list(self.conflict_observation_ids)
        return result


@dataclass(frozen=True)
class CurrentSituationModel:
    scope: str
    generated_at: str
    claims: tuple[SituationClaim, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "scope": self.scope,
            "generated_at": self.generated_at,
            "claims": [claim.to_dict() for claim in self.claims],
        }


class ContextStateStore:
    """SQLite persistence for temporary, source-attributed observations."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS context_sources (
                source_id TEXT PRIMARY KEY,
                source_kind TEXT NOT NULL,
                scope TEXT NOT NULL,
                trust_profile TEXT NOT NULL,
                enabled INTEGER NOT NULL,
                metadata_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS context_observations (
                observation_id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                subject TEXT NOT NULL,
                predicate TEXT NOT NULL,
                value_json TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                received_at TEXT NOT NULL,
                expires_at TEXT,
                scope TEXT NOT NULL,
                confidence REAL NOT NULL,
                provenance_json TEXT NOT NULL,
                content_hash TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                FOREIGN KEY(source_id) REFERENCES context_sources(source_id)
            )
            """
        )
        self.state.execute(
            "CREATE INDEX IF NOT EXISTS idx_context_key_time ON context_observations(scope, subject, predicate, observed_at)"
        )
        self.state.execute(
            "CREATE INDEX IF NOT EXISTS idx_context_expiry ON context_observations(expires_at)"
        )

    def register_source(self, source: ContextSource) -> ContextSource:
        now = _now()
        self.state.execute(
            """
            INSERT INTO context_sources(source_id, source_kind, scope, trust_profile,
                enabled, metadata_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_id) DO UPDATE SET
                source_kind=excluded.source_kind, scope=excluded.scope,
                trust_profile=excluded.trust_profile, enabled=excluded.enabled,
                metadata_json=excluded.metadata_json, updated_at=excluded.updated_at
            """,
            (source.source_id, source.source_kind, source.scope, source.trust_profile,
             int(source.enabled), _json(source.metadata or {}), now, now),
        )
        return source

    def get_source(self, source_id: str) -> ContextSource | None:
        row = self.state.fetch_one(
            "SELECT source_id, source_kind, scope, trust_profile, enabled, metadata_json FROM context_sources WHERE source_id = ?",
            (source_id,),
        )
        if row is None:
            return None
        return ContextSource(row[0], row[1], row[2], row[3], bool(row[4]), json.loads(row[5]))

    def append(self, observation: Observation) -> Observation:
        source = self.get_source(observation.source_id)
        if source is None:
            raise ContextObservationError("observation source is not registered")
        if not source.enabled:
            raise ContextObservationError("observation source is disabled")
        if source.scope != observation.scope:
            raise ContextObservationError("observation scope does not match source scope")
        value_json = _json(observation.value)
        provenance_json = _json(observation.provenance or {})
        content_hash = hashlib.sha256(
            "|".join((observation.source_id, observation.scope, observation.subject,
                       observation.predicate, value_json, observation.observed_at,
                       observation.expires_at or "")).encode("utf-8")
        ).hexdigest()
        existing = self.state.fetch_one(
            "SELECT observation_id FROM context_observations WHERE content_hash = ?",
            (content_hash,),
        )
        if existing is not None:
            stored = self.get(existing[0])
            if stored is None:
                raise ContextObservationError("context observation index is inconsistent")
            return stored
        self.state.execute(
            """
            INSERT INTO context_observations(observation_id, source_id, subject,
                predicate, value_json, observed_at, received_at, expires_at,
                scope, confidence, provenance_json, content_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (observation.observation_id, observation.source_id, observation.subject,
             observation.predicate, value_json, observation.observed_at,
             observation.received_at, observation.expires_at, observation.scope,
             observation.confidence, provenance_json, content_hash, _now()),
        )
        return observation

    def get(self, observation_id: str) -> Observation | None:
        row = self.state.fetch_one(
            """SELECT observation_id, source_id, subject, predicate, value_json,
               observed_at, received_at, expires_at, scope, confidence, provenance_json
               FROM context_observations WHERE observation_id = ?""",
            (observation_id,),
        )
        if row is None:
            return None
        return Observation(row[0], row[1], row[2], row[3], json.loads(row[4]), row[5], row[6], row[8], row[9], row[7], json.loads(row[10]))

    def list_for_scope(self, scope: str) -> list[Observation]:
        rows = self.state.fetch_all(
            """SELECT observation_id FROM context_observations WHERE scope = ?
               ORDER BY observed_at DESC, received_at DESC, observation_id DESC""",
            (scope,),
        )
        observations: list[Observation] = []
        for row in rows:
            observation = self.get(row[0])
            if observation is not None:
                observations.append(observation)
        return observations


class ContextObservationService:
    """Phase 4 service for real source observations and situation derivation."""

    def __init__(self, state: SandyState) -> None:
        self.store = ContextStateStore(state)

    def initialize(self) -> None:
        self.store.initialize()

    def register_source(self, **kwargs: Any) -> ContextSource:
        source = ContextSource(**kwargs)
        return self.store.register_source(source)

    def record_observation(
        self,
        *,
        source_id: str,
        subject: str,
        predicate: str,
        value: Any,
        observed_at: str,
        scope: str,
        confidence: float,
        received_at: str | None = None,
        expires_at: str | None = None,
        provenance: dict[str, Any] | None = None,
        observation_id: str | None = None,
    ) -> Observation:
        observation = Observation(
            observation_id=observation_id or f"observation-{uuid4().hex}",
            source_id=source_id,
            subject=subject,
            predicate=predicate,
            value=value,
            observed_at=observed_at,
            received_at=received_at or _now(),
            expires_at=expires_at,
            scope=scope,
            confidence=confidence,
            provenance=provenance or {},
        )
        return self.store.append(observation)

    def current_situation(self, scope: str, *, now: str | None = None) -> CurrentSituationModel:
        moment = _parse_time(now, "now") if now else datetime.now(timezone.utc)
        observations = [
            item for item in self.store.list_for_scope(scope)
            if _parse_time(item.observed_at, "observed_at") <= moment
            and (item.expires_at is None or _parse_time(item.expires_at, "expires_at") > moment)
        ]
        grouped: dict[tuple[str, str], list[Observation]] = {}
        for item in observations:
            grouped.setdefault((item.subject, item.predicate), []).append(item)
        claims: list[SituationClaim] = []
        for (subject, predicate), items in grouped.items():
            items.sort(key=lambda item: (_parse_time(item.observed_at, "observed_at"), _parse_time(item.received_at, "received_at")), reverse=True)
            current = items[0]
            conflicts = [item for item in items[1:] if item.value != current.value]
            status = "conflicted" if conflicts else "current"
            confidence = min(current.confidence, max(0.0, current.confidence - 0.15)) if conflicts else current.confidence
            claims.append(SituationClaim(
                subject=subject,
                predicate=predicate,
                value=current.value,
                confidence=confidence,
                status=status,
                valid_at=current.observed_at,
                supporting_observation_ids=(current.observation_id,),
                conflict_observation_ids=tuple(item.observation_id for item in conflicts),
            ))
        claims.sort(key=lambda claim: (claim.subject, claim.predicate))
        return CurrentSituationModel(scope=scope, generated_at=_iso(moment), claims=tuple(claims))
