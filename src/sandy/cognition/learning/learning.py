from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from src.sandy.cognition.knowledge.knowledge import Knowledge, KnowledgeStore
from src.sandy.cognition.memory.memory import (
    MEMORY_SOURCE_LEARNING,
    MEMORY_SOURCE_USER_CORRECTION,
    MEMORY_STATUS_SUPERSEDED,
    Memory,
    MemoryStore,
)
from src.sandy.infrastructure.persistence.state import SandyState


EXPERIENCE_TYPES = frozenset(
    {
        "conversation",
        "action",
        "outcome",
        "correction",
        "decision",
        "prediction",
        "agent_task",
        "capability_use",
    }
)
SIGNAL_TYPES = frozenset(
    {
        "positive_outcome",
        "negative_outcome",
        "user_correction",
        "user_preference",
        "failure_pattern",
        "success_pattern",
        "capability_feedback",
        "decision_feedback",
        "prediction_feedback",
        "explicit_instruction",
        "repeated_behavior",
        "clarification",
    }
)
SIGNAL_STATUSES = frozenset(
    {"observed", "reviewed", "accepted", "rejected", "applied"}
)
CANDIDATE_STATUSES = frozenset(
    {
        "tentative",
        "active",
        "confirmed",
        "rejected",
        "superseded",
        "corrected",
    }
)
CANDIDATE_TYPES = frozenset(
    {
        "preference",
        "correction",
        "pattern",
        "explicit_instruction",
    }
)
LEARNING_SOURCES = frozenset(
    {
        "user",
        "conversation",
        "memory",
        "knowledge",
        "action",
        "outcome",
        "prediction",
        "decision",
        "agent",
        "system",
        "explicit",
    }
)
APPLY_TARGETS = frozenset({"memory", "knowledge", "interaction_preference", "capability_metadata"})


@dataclass
class CorrectionResult:
    """Result of an explicit correction applied through the learning lifecycle."""

    experience: Experience
    signal: LearningSignal
    memory: Memory
    previous_content: str
    knowledge: Knowledge | None = None
    archive_memory: Memory | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "experience": self.experience.to_dict(),
            "signal": self.signal.to_dict(),
            "memory": self.memory.to_dict(),
            "previous_content": self.previous_content,
            "knowledge": asdict(self.knowledge) if self.knowledge is not None else None,
            "archive_memory": (
                self.archive_memory.to_dict() if self.archive_memory is not None else None
            ),
        }


class LearningError(ValueError):
    """Raised for invalid learning operations."""


@dataclass(frozen=True)
class LearningCandidate:
    """Bounded candidate learning — not automatically durable truth."""

    candidate_id: str
    learning_type: str
    subject: str
    claim: str
    source: str
    confidence: float
    reason: str
    status: str
    created_at: str
    updated_at: str
    conversation_id: str | None = None
    request_id: str | None = None
    experience_id: str | None = None
    observation_count: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clamp01(value: float, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise LearningError(f"{label} must be a number") from exc
    if not 0.0 <= number <= 1.0:
        raise LearningError(f"{label} must be between 0.0 and 1.0")
    return number


@dataclass(frozen=True)
class Experience:
    experience_id: str
    experience_type: str
    source: str
    description: str
    context_reference: str | None
    action_id: str | None
    agent_task_id: str | None
    goal_id: str | None
    plan_id: str | None
    decision_id: str | None
    prediction_id: str | None
    capability_id: str | None
    outcome: dict[str, Any]
    success: bool | None
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class LearningSignal:
    learning_signal_id: str
    experience_id: str
    signal_type: str
    content: str
    strength: float
    confidence: float
    source: str
    status: str
    apply_target: str | None
    applied_reference: str | None
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ExperienceStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS experiences (
                experience_id TEXT PRIMARY KEY,
                experience_type TEXT NOT NULL,
                source TEXT NOT NULL,
                description TEXT NOT NULL,
                context_reference TEXT,
                action_id TEXT,
                agent_task_id TEXT,
                goal_id TEXT,
                plan_id TEXT,
                decision_id TEXT,
                prediction_id TEXT,
                capability_id TEXT,
                outcome TEXT NOT NULL DEFAULT '{}',
                success INTEGER,
                created_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_experiences_type
            ON experiences (experience_type)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_experiences_created
            ON experiences (created_at)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_experiences_source
            ON experiences (source)
            """
        )

    def create(
        self,
        experience_type: str,
        description: str,
        *,
        source: str = "system",
        context_reference: str | None = None,
        action_id: str | None = None,
        agent_task_id: str | None = None,
        goal_id: str | None = None,
        plan_id: str | None = None,
        decision_id: str | None = None,
        prediction_id: str | None = None,
        capability_id: str | None = None,
        outcome: dict[str, Any] | None = None,
        success: bool | None = None,
        experience_id: str | None = None,
    ) -> Experience:
        if experience_type not in EXPERIENCE_TYPES:
            raise LearningError(f"Invalid experience_type: {experience_type}")
        if source not in LEARNING_SOURCES:
            raise LearningError(f"Invalid source: {source}")
        if not description.strip():
            raise LearningError("description must be non-empty")
        if experience_id is None:
            experience_id = f"exp-{uuid4().hex}"
        if self.get(experience_id) is not None:
            raise LearningError(f"Experience already exists: {experience_id}")
        payload = outcome or {}
        if not isinstance(payload, dict):
            raise LearningError("outcome must be an object")
        try:
            payload = json.loads(json.dumps(payload))
        except (TypeError, ValueError) as exc:
            raise LearningError("outcome must be JSON-serializable") from exc
        now = _now()
        experience = Experience(
            experience_id=experience_id,
            experience_type=experience_type,
            source=source,
            description=description.strip(),
            context_reference=context_reference,
            action_id=action_id,
            agent_task_id=agent_task_id,
            goal_id=goal_id,
            plan_id=plan_id,
            decision_id=decision_id,
            prediction_id=prediction_id,
            capability_id=capability_id,
            outcome=payload,
            success=success,
            created_at=now,
        )
        self.state.execute(
            """
            INSERT INTO experiences (
                experience_id, experience_type, source, description,
                context_reference, action_id, agent_task_id, goal_id, plan_id,
                decision_id, prediction_id, capability_id, outcome, success,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                experience.experience_id,
                experience.experience_type,
                experience.source,
                experience.description,
                experience.context_reference,
                experience.action_id,
                experience.agent_task_id,
                experience.goal_id,
                experience.plan_id,
                experience.decision_id,
                experience.prediction_id,
                experience.capability_id,
                json.dumps(experience.outcome),
                None if experience.success is None else (1 if experience.success else 0),
                experience.created_at,
            ),
        )
        return experience

    def get(self, experience_id: str) -> Experience | None:
        row = self.state.fetch_one(
            """
            SELECT experience_id, experience_type, source, description,
                   context_reference, action_id, agent_task_id, goal_id, plan_id,
                   decision_id, prediction_id, capability_id, outcome, success,
                   created_at
            FROM experiences WHERE experience_id = ?
            """,
            (experience_id,),
        )
        if row is None:
            return None
        return self._row_to_experience(row)

    def list(
        self,
        *,
        experience_type: str | None = None,
        limit: int | None = None,
    ) -> list[Experience]:
        query = """
            SELECT experience_id, experience_type, source, description,
                   context_reference, action_id, agent_task_id, goal_id, plan_id,
                   decision_id, prediction_id, capability_id, outcome, success,
                   created_at
            FROM experiences
        """
        params: list[Any] = []
        if experience_type is not None:
            query += " WHERE experience_type = ?"
            params.append(experience_type)
        query += " ORDER BY created_at DESC, experience_id DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        rows = self.state.fetch_all(query, tuple(params))
        return [self._row_to_experience(row) for row in rows]

    def _row_to_experience(self, row: tuple[Any, ...]) -> Experience:
        success = None if row[13] is None else bool(row[13])
        return Experience(
            experience_id=row[0],
            experience_type=row[1],
            source=row[2],
            description=row[3],
            context_reference=row[4],
            action_id=row[5],
            agent_task_id=row[6],
            goal_id=row[7],
            plan_id=row[8],
            decision_id=row[9],
            prediction_id=row[10],
            capability_id=row[11],
            outcome=json.loads(row[12] or "{}"),
            success=success,
            created_at=row[14],
        )


class LearningSignalStore:
    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS learning_signals (
                learning_signal_id TEXT PRIMARY KEY,
                experience_id TEXT NOT NULL,
                signal_type TEXT NOT NULL,
                content TEXT NOT NULL,
                strength REAL NOT NULL,
                confidence REAL NOT NULL,
                source TEXT NOT NULL,
                status TEXT NOT NULL,
                apply_target TEXT,
                applied_reference TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (experience_id) REFERENCES experiences(experience_id)
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_learning_signals_status
            ON learning_signals (status)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_learning_signals_type
            ON learning_signals (signal_type)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_learning_signals_created
            ON learning_signals (created_at)
            """
        )

    def create(
        self,
        experience_id: str,
        signal_type: str,
        content: str,
        *,
        strength: float = 0.5,
        confidence: float = 0.5,
        source: str = "system",
        status: str = "observed",
        apply_target: str | None = None,
        learning_signal_id: str | None = None,
    ) -> LearningSignal:
        if signal_type not in SIGNAL_TYPES:
            raise LearningError(f"Invalid signal_type: {signal_type}")
        if source not in LEARNING_SOURCES:
            raise LearningError(f"Invalid source: {source}")
        if status not in SIGNAL_STATUSES:
            raise LearningError(f"Invalid status: {status}")
        if apply_target is not None and apply_target not in APPLY_TARGETS:
            raise LearningError(f"Invalid apply_target: {apply_target}")
        if not content.strip():
            raise LearningError("content must be non-empty")
        strength = _clamp01(strength, "strength")
        confidence = _clamp01(confidence, "confidence")
        if learning_signal_id is None:
            learning_signal_id = f"learn-{uuid4().hex}"
        if self.get(learning_signal_id) is not None:
            raise LearningError(f"Learning signal already exists: {learning_signal_id}")
        now = _now()
        signal = LearningSignal(
            learning_signal_id=learning_signal_id,
            experience_id=experience_id,
            signal_type=signal_type,
            content=content.strip(),
            strength=strength,
            confidence=confidence,
            source=source,
            status=status,
            apply_target=apply_target,
            applied_reference=None,
            created_at=now,
            updated_at=now,
        )
        self.state.execute(
            """
            INSERT INTO learning_signals (
                learning_signal_id, experience_id, signal_type, content,
                strength, confidence, source, status, apply_target,
                applied_reference, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                signal.learning_signal_id,
                signal.experience_id,
                signal.signal_type,
                signal.content,
                signal.strength,
                signal.confidence,
                signal.source,
                signal.status,
                signal.apply_target,
                signal.applied_reference,
                signal.created_at,
                signal.updated_at,
            ),
        )
        return signal

    def get(self, learning_signal_id: str) -> LearningSignal | None:
        row = self.state.fetch_one(
            """
            SELECT learning_signal_id, experience_id, signal_type, content,
                   strength, confidence, source, status, apply_target,
                   applied_reference, created_at, updated_at
            FROM learning_signals WHERE learning_signal_id = ?
            """,
            (learning_signal_id,),
        )
        if row is None:
            return None
        return self._row_to_signal(row)

    def list(
        self,
        *,
        status: str | None = None,
        limit: int | None = None,
    ) -> list[LearningSignal]:
        query = """
            SELECT learning_signal_id, experience_id, signal_type, content,
                   strength, confidence, source, status, apply_target,
                   applied_reference, created_at, updated_at
            FROM learning_signals
        """
        params: list[Any] = []
        if status is not None:
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC, learning_signal_id DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        rows = self.state.fetch_all(query, tuple(params))
        return [self._row_to_signal(row) for row in rows]

    def update_status(
        self,
        learning_signal_id: str,
        status: str,
        *,
        applied_reference: str | None = None,
    ) -> LearningSignal:
        signal = self.get(learning_signal_id)
        if signal is None:
            raise LearningError(f"Unknown learning signal: {learning_signal_id}")
        if status not in SIGNAL_STATUSES:
            raise LearningError(f"Invalid status: {status}")
        now = _now()
        self.state.execute(
            """
            UPDATE learning_signals SET
                status=?, applied_reference=?, updated_at=?
            WHERE learning_signal_id=?
            """,
            (
                status,
                applied_reference
                if applied_reference is not None
                else signal.applied_reference,
                now,
                learning_signal_id,
            ),
        )
        updated = self.get(learning_signal_id)
        assert updated is not None
        return updated

    def _row_to_signal(self, row: tuple[Any, ...]) -> LearningSignal:
        return LearningSignal(
            learning_signal_id=row[0],
            experience_id=row[1],
            signal_type=row[2],
            content=row[3],
            strength=float(row[4]),
            confidence=float(row[5]),
            source=row[6],
            status=row[7],
            apply_target=row[8],
            applied_reference=row[9],
            created_at=row[10],
            updated_at=row[11],
        )


class LearningCandidateStore:
    """Persists bounded learning candidates (not automatic durable truth)."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS learning_candidates (
                candidate_id TEXT PRIMARY KEY,
                learning_type TEXT NOT NULL,
                subject TEXT NOT NULL,
                claim TEXT NOT NULL,
                source TEXT NOT NULL,
                confidence REAL NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL,
                conversation_id TEXT,
                request_id TEXT,
                experience_id TEXT,
                observation_count INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_learning_candidates_subject
            ON learning_candidates (subject)
            """
        )

    def get(self, candidate_id: str) -> LearningCandidate | None:
        row = self.state.fetch_one(
            """
            SELECT candidate_id, learning_type, subject, claim, source, confidence,
                   reason, status, conversation_id, request_id, experience_id,
                   observation_count, created_at, updated_at
            FROM learning_candidates WHERE candidate_id = ?
            """,
            (candidate_id,),
        )
        if row is None:
            return None
        return self._row_to_candidate(row)

    def find_active(
        self,
        *,
        learning_type: str,
        subject: str,
        claim: str,
    ) -> LearningCandidate | None:
        rows = self.state.fetch_all(
            """
            SELECT candidate_id, learning_type, subject, claim, source, confidence,
                   reason, status, conversation_id, request_id, experience_id,
                   observation_count, created_at, updated_at
            FROM learning_candidates
            WHERE learning_type = ? AND subject = ? AND claim = ?
              AND status IN ('tentative', 'active', 'confirmed')
            ORDER BY updated_at DESC
            """,
            (learning_type, subject, claim),
        )
        if not rows:
            return None
        return self._row_to_candidate(rows[0])

    def list(
        self,
        *,
        status: str | None = None,
        limit: int = 20,
    ) -> list[LearningCandidate]:
        limit = max(0, int(limit))
        if status is None:
            rows = self.state.fetch_all(
                """
                SELECT candidate_id, learning_type, subject, claim, source, confidence,
                       reason, status, conversation_id, request_id, experience_id,
                       observation_count, created_at, updated_at
                FROM learning_candidates
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (limit,),
            )
        else:
            rows = self.state.fetch_all(
                """
                SELECT candidate_id, learning_type, subject, claim, source, confidence,
                       reason, status, conversation_id, request_id, experience_id,
                       observation_count, created_at, updated_at
                FROM learning_candidates
                WHERE status = ?
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (status, limit),
            )
        return [self._row_to_candidate(row) for row in rows]

    def upsert(self, candidate: LearningCandidate) -> LearningCandidate:
        self.state.execute(
            """
            INSERT INTO learning_candidates (
                candidate_id, learning_type, subject, claim, source, confidence,
                reason, status, conversation_id, request_id, experience_id,
                observation_count, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(candidate_id) DO UPDATE SET
                confidence=excluded.confidence,
                reason=excluded.reason,
                status=excluded.status,
                observation_count=excluded.observation_count,
                updated_at=excluded.updated_at,
                experience_id=excluded.experience_id,
                request_id=excluded.request_id
            """,
            (
                candidate.candidate_id,
                candidate.learning_type,
                candidate.subject,
                candidate.claim,
                candidate.source,
                candidate.confidence,
                candidate.reason,
                candidate.status,
                candidate.conversation_id,
                candidate.request_id,
                candidate.experience_id,
                candidate.observation_count,
                candidate.created_at,
                candidate.updated_at,
            ),
        )
        return candidate

    def _row_to_candidate(self, row: tuple[Any, ...]) -> LearningCandidate:
        return LearningCandidate(
            candidate_id=row[0],
            learning_type=row[1],
            subject=row[2],
            claim=row[3],
            source=row[4],
            confidence=float(row[5]),
            reason=row[6],
            status=row[7],
            conversation_id=row[8],
            request_id=row[9],
            experience_id=row[10],
            observation_count=int(row[11]),
            created_at=row[12],
            updated_at=row[13],
        )


class LearningService:
    """Experience and learning-signal recorder. Never auto-mutates Sandy."""

    def __init__(
        self,
        state: SandyState,
        *,
        memory: MemoryStore | None = None,
        knowledge: KnowledgeStore | None = None,
        learning_enabled: bool = True,
        recent_experience_limit: int = 5,
        recent_learning_signal_limit: int = 5,
        security_service: Any | None = None,
        personality_service: Any | None = None,
    ) -> None:
        self.state = state
        self.memory = memory
        self.knowledge = knowledge
        self.experiences = ExperienceStore(state)
        self.signals = LearningSignalStore(state)
        self.candidates = LearningCandidateStore(state)
        self.learning_enabled = learning_enabled
        self.recent_experience_limit = max(1, recent_experience_limit)
        self.recent_learning_signal_limit = max(1, recent_learning_signal_limit)
        self.security_service = security_service
        self.personality_service = personality_service

    def initialize(self) -> None:
        self.experiences.initialize()
        self.signals.initialize()
        self.candidates.initialize()

    def record_experience(self, *args: Any, **kwargs: Any) -> Experience:
        if not self.learning_enabled:
            raise LearningError("Learning is disabled")
        return self.experiences.create(*args, **kwargs)

    def create_learning_signal(self, *args: Any, **kwargs: Any) -> LearningSignal:
        if not self.learning_enabled:
            raise LearningError("Learning is disabled")
        experience_id = kwargs.get("experience_id")
        if experience_id is None and args:
            experience_id = args[0]
        if experience_id is None or self.experiences.get(str(experience_id)) is None:
            raise LearningError(f"Unknown experience: {experience_id}")
        return self.signals.create(*args, **kwargs)

    def get_experience(self, experience_id: str) -> Experience | None:
        return self.experiences.get(experience_id)

    def list_experiences(self, **kwargs: Any) -> list[Experience]:
        return self.experiences.list(**kwargs)

    def get_learning_signal(self, learning_signal_id: str) -> LearningSignal | None:
        return self.signals.get(learning_signal_id)

    def list_learning_signals(self, **kwargs: Any) -> list[LearningSignal]:
        return self.signals.list(**kwargs)

    def review_signal(self, learning_signal_id: str) -> LearningSignal:
        signal = self._require_signal(learning_signal_id)
        if signal.status not in {"observed"}:
            raise LearningError(f"Cannot review from status: {signal.status}")
        return self.signals.update_status(learning_signal_id, "reviewed")

    def accept_signal(self, learning_signal_id: str) -> LearningSignal:
        signal = self._require_signal(learning_signal_id)
        if signal.status not in {"observed", "reviewed"}:
            raise LearningError(f"Cannot accept from status: {signal.status}")
        return self.signals.update_status(learning_signal_id, "accepted")

    def reject_signal(self, learning_signal_id: str) -> LearningSignal:
        signal = self._require_signal(learning_signal_id)
        if signal.status in {"applied", "rejected"}:
            raise LearningError(f"Cannot reject from status: {signal.status}")
        return self.signals.update_status(learning_signal_id, "rejected")

    def apply_signal(
        self,
        learning_signal_id: str,
        *,
        target: str | None = None,
        principal_id: str | None = None,
    ) -> LearningSignal:
        """Explicit application only. Does not execute actions or change permissions."""
        signal = self._require_signal(learning_signal_id)
        if signal.status == "rejected":
            raise LearningError("Rejected signal cannot be applied")
        if signal.status not in {"accepted"}:
            raise LearningError("Signal must be accepted before apply")
        apply_target = target or signal.apply_target
        if apply_target is None:
            raise LearningError("apply_target is required")

        # Learning must never mutate security / permissions / trust / policy.
        blocked_targets = {
            "security",
            "permission",
            "policy",
            "principal",
            "trust",
            "capability_enable",
            "approval",
        }
        if apply_target in blocked_targets or apply_target.startswith("security"):
            if self.security_service is not None:
                self.security_service.record_event(
                    "learning_application_denied",
                    reason="Learning cannot modify security state",
                    principal_id=principal_id,
                    resource="security",
                    operation="apply_learning",
                    decision="denied",
                )
            raise LearningError("Learning cannot modify security state")

        if apply_target not in APPLY_TARGETS:
            raise LearningError(f"Invalid apply_target: {apply_target}")

        if self.security_service is not None:
            actor = principal_id or "user-primary"
            decision = self.security_service.authorize(
                actor, "apply_learning", "learning_signal"
            )
            if not decision.allowed:
                self.security_service.record_event(
                    "learning_application_denied",
                    reason=decision.reason,
                    principal_id=actor,
                    resource="learning_signal",
                    operation="apply_learning",
                    decision="denied",
                )
                raise LearningError(decision.reason)

        if apply_target in {"capability_metadata"}:
            raise LearningError(
                f"Phase 1 apply target not implemented: {apply_target}"
            )
        if apply_target == "interaction_preference":
            if self.personality_service is None:
                raise LearningError(
                    "Personality service is required to apply interaction preferences"
                )
            formatting = _infer_formatting_preference(signal.content)
            if formatting is None:
                raise LearningError(
                    "Cannot map preference signal to a known formatting preference"
                )
            prefs = self.personality_service.set_interaction_preference(
                formatting_preference=formatting,
                source="explicit",
            )
            return self.signals.update_status(
                learning_signal_id,
                "applied",
                applied_reference=getattr(prefs, "preference_id", "preference-primary"),
            )
        if apply_target == "knowledge":
            if self.knowledge is None:
                raise LearningError("Knowledge store is required to apply to knowledge")
            # Non-correction knowledge apply: store as explicit knowledge note.
            from src.sandy.cognition.knowledge.knowledge import create_knowledge

            item = create_knowledge(
                knowledge_id=f"knowledge-learning-{uuid4().hex[:12]}",
                knowledge_type="learning",
                subject="learning_signal",
                content=f"[learning:{signal.signal_type}] {signal.content}",
            )
            self.knowledge.remember(item)
            return self.signals.update_status(
                learning_signal_id,
                "applied",
                applied_reference=item.knowledge_id,
            )
        if self.memory is None:
            raise LearningError("Memory store is required to apply to memory")
        memory = self.memory.remember(
            memory_type="learning",
            content=f"[learning:{signal.signal_type}] {signal.content}",
            source=MEMORY_SOURCE_LEARNING,
        )
        return self.signals.update_status(
            learning_signal_id,
            "applied",
            applied_reference=memory.memory_id,
        )

    def record_action_outcome_experience(
        self,
        *,
        action_id: str,
        capability_id: str | None,
        success: bool,
        outcome: dict[str, Any],
        description: str | None = None,
    ) -> tuple[Experience, LearningSignal]:
        outcome_id = None
        if isinstance(outcome, dict):
            outcome_id = outcome.get("outcome_id")
        # Idempotent correlation for the same action outcome.
        experience_id = f"exp-outcome-{action_id}-{outcome_id or 'na'}"
        existing = self.get_experience(experience_id)
        if existing is not None:
            signals = self.signals.list(limit=50)
            for signal in signals:
                if signal.experience_id == existing.experience_id:
                    return existing, signal
            # Experience exists without signal — recreate signal once.
            signal = self.create_learning_signal(
                existing.experience_id,
                "positive_outcome" if success else "failure_pattern",
                existing.description,
                strength=0.6 if success else 0.7,
                confidence=0.8,
                source="outcome",
                apply_target=None,
                learning_signal_id=f"sig-{experience_id}",
            )
            return existing, signal

        experience = self.record_experience(
            "outcome" if success else "capability_use",
            description
            or (
                f"Action {action_id} succeeded"
                if success
                else f"Action {action_id} failed"
            ),
            source="outcome",
            action_id=action_id,
            capability_id=capability_id,
            outcome=outcome,
            success=success,
            experience_id=experience_id,
        )
        signal = self.create_learning_signal(
            experience.experience_id,
            "positive_outcome" if success else "failure_pattern",
            experience.description,
            strength=0.6 if success else 0.7,
            confidence=0.8,
            source="outcome",
            apply_target=None,
            learning_signal_id=f"sig-{experience_id}",
        )
        return experience, signal

    def record_intelligence_interaction(
        self,
        *,
        request_id: str,
        conversation_id: str,
        success: bool,
    ) -> Experience | None:
        """
        Stage 2G: bounded experience for a completed intelligence turn.

        Does NOT write Memory or Knowledge.
        Does NOT treat model output as trusted fact.
        Does NOT create an auto-applied learning signal.
        Returns None when learning is disabled.
        """
        if not self.learning_enabled:
            return None
        if not isinstance(request_id, str) or not request_id.strip():
            raise LearningError("request_id must be non-empty")
        if not isinstance(conversation_id, str) or not conversation_id.strip():
            raise LearningError("conversation_id must be non-empty")
        # Idempotent correlation: stable experience id per request.
        experience_id = f"exp-{request_id.strip()}"
        existing = self.get_experience(experience_id)
        if existing is not None:
            return existing
        return self.record_experience(
            "conversation",
            (
                f"Intelligence interaction recorded for conversation "
                f"{conversation_id.strip()}"
            ),
            source="conversation",
            context_reference=f"{conversation_id.strip()}:{request_id.strip()}",
            success=success,
            experience_id=experience_id,
            outcome={
                "request_id": request_id.strip(),
                "conversation_id": conversation_id.strip(),
                # Intentionally omit prompts, responses, and private content.
            },
        )

    def record_correction(
        self,
        content: str,
        *,
        source: str = "user",
    ) -> tuple[Experience, LearningSignal]:
        experience = self.record_experience(
            "correction",
            content,
            source=source,
            success=None,
        )
        signal = self.create_learning_signal(
            experience.experience_id,
            "user_correction",
            content,
            strength=0.8,
            confidence=0.9,
            source=source,
            apply_target="memory",
        )
        return experience, signal

    def apply_correction(
        self,
        corrected_content: str,
        *,
        memory_id: str,
        knowledge_id: str | None = None,
        principal_id: str | None = None,
        source: str = "user",
    ) -> CorrectionResult:
        """
        Explicit correction workflow:

        user correction → learning signal → authorization → review/accept
        → atomic durable update → applied.

        Ordinary conversation does not call this. Only an explicit correction
        (correction=True / this API) mutates durable Memory / Knowledge.
        """
        if not isinstance(corrected_content, str) or not corrected_content.strip():
            raise LearningError("corrected_content must be non-empty")
        if self.memory is None:
            raise LearningError("Memory store is required to apply corrections")

        existing = self.memory.recall(memory_id)
        if existing is None:
            raise LearningError(f"Unknown memory: {memory_id}")

        # Prefer explicit knowledge_id; otherwise follow memory linkage.
        target_knowledge_id = knowledge_id or existing.related_knowledge_id
        if target_knowledge_id is not None:
            if self.knowledge is None:
                raise LearningError(
                    "Knowledge store is required to correct related knowledge"
                )
            knowledge_item = self.knowledge.recall(target_knowledge_id)
            if knowledge_item is None:
                raise LearningError(f"Unknown knowledge: {target_knowledge_id}")

        actor = principal_id or "user-primary"
        # Authorize before accepting — denied actors must not leave accepted signals.
        if self.security_service is not None:
            decision = self.security_service.authorize(
                actor, "apply_learning", "learning_signal"
            )
            if not decision.allowed:
                self.security_service.record_event(
                    "learning_application_denied",
                    reason=decision.reason,
                    principal_id=actor,
                    resource="learning_signal",
                    operation="apply_learning",
                    decision="denied",
                )
                raise LearningError(decision.reason)

        description = (
            f"Explicit user correction for memory {memory_id}: "
            f"{corrected_content.strip()}"
        )
        experience, signal = self.record_correction(description, source=source)
        self.review_signal(signal.learning_signal_id)
        self.accept_signal(signal.learning_signal_id)

        previous_content = existing.content
        corrected = corrected_content.strip()
        archive_id = f"memory-{uuid4().hex}"
        now = _now()
        related_id = target_knowledge_id or existing.related_knowledge_id

        try:
            with self.state.transaction() as tx:
                tx.execute(
                    """
                    INSERT INTO memories (
                        memory_id, memory_type, content, created_at,
                        status, source, updated_at, superseded_by,
                        related_knowledge_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        archive_id,
                        existing.memory_type,
                        previous_content,
                        now,
                        MEMORY_STATUS_SUPERSEDED,
                        existing.source,
                        now,
                        existing.memory_id,
                        existing.related_knowledge_id,
                    ),
                )
                tx.execute(
                    """
                    UPDATE memories
                    SET content = ?,
                        source = ?,
                        related_knowledge_id = ?,
                        updated_at = ?
                    WHERE memory_id = ?
                    """,
                    (
                        corrected,
                        MEMORY_SOURCE_USER_CORRECTION,
                        related_id,
                        now,
                        memory_id,
                    ),
                )
                if target_knowledge_id is not None:
                    tx.execute(
                        """
                        UPDATE knowledge
                        SET content = ?, updated_at = ?
                        WHERE knowledge_id = ?
                        """,
                        (corrected, now, target_knowledge_id),
                    )
                tx.execute(
                    """
                    UPDATE learning_signals
                    SET status = ?, applied_reference = ?, updated_at = ?
                    WHERE learning_signal_id = ?
                    """,
                    ("applied", memory_id, now, signal.learning_signal_id),
                )
        except Exception as exc:  # noqa: BLE001
            # Leave signal accepted but not applied — do not partial-commit durables.
            raise LearningError(
                f"Correction durable update failed atomically: {exc}"
            ) from exc

        applied = self.signals.get(signal.learning_signal_id)
        assert applied is not None and applied.status == "applied"
        refreshed = self.memory.recall(memory_id)
        assert refreshed is not None
        archive = self.memory.recall(archive_id)
        updated_knowledge = (
            self.knowledge.recall(target_knowledge_id)
            if target_knowledge_id is not None and self.knowledge is not None
            else None
        )
        return CorrectionResult(
            experience=experience,
            signal=applied,
            memory=refreshed,
            previous_content=previous_content,
            knowledge=updated_knowledge,
            archive_memory=archive,
        )

    def record_prediction_feedback(
        self,
        prediction_id: str,
        description: str,
        *,
        success: bool | None,
        outcome: dict[str, Any] | None = None,
    ) -> tuple[Experience, LearningSignal]:
        experience = self.record_experience(
            "prediction",
            description,
            source="prediction",
            prediction_id=prediction_id,
            outcome=outcome or {},
            success=success,
        )
        signal = self.create_learning_signal(
            experience.experience_id,
            "prediction_feedback",
            description,
            strength=0.5,
            confidence=0.6,
            source="prediction",
        )
        return experience, signal

    def record_decision_feedback(
        self,
        decision_id: str,
        description: str,
        *,
        success: bool | None,
        outcome: dict[str, Any] | None = None,
    ) -> tuple[Experience, LearningSignal]:
        experience = self.record_experience(
            "decision",
            description,
            source="decision",
            decision_id=decision_id,
            outcome=outcome or {},
            success=success,
        )
        signal = self.create_learning_signal(
            experience.experience_id,
            "decision_feedback",
            description,
            strength=0.5,
            confidence=0.6,
            source="decision",
        )
        return experience, signal

    def explain_learning(self, learning_signal_id: str) -> dict[str, Any]:
        signal = self._require_signal(learning_signal_id)
        experience = self.experiences.get(signal.experience_id)
        return {
            "learning_signal": signal.to_dict(),
            "experience": experience.to_dict() if experience else None,
            "reviewed": signal.status in {"reviewed", "accepted", "applied", "rejected"},
            "accepted": signal.status in {"accepted", "applied"},
            "applied": signal.status == "applied",
            "note": "Observed does not mean accepted or applied.",
        }

    def list_candidates(self, **kwargs: Any) -> list[LearningCandidate]:
        return self.candidates.list(**kwargs)

    def get_candidate(self, candidate_id: str) -> LearningCandidate | None:
        return self.candidates.get(candidate_id)

    def ingest_conversation_turn(
        self,
        *,
        request_id: str,
        conversation_id: str,
        user_content: str,
        conversational_state: Any | None = None,
        experience_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Stage 7: interpret conversation signals conservatively.

        Creates observed signals / tentative candidates only.
        Never auto-applies to Memory/Knowledge/Security.
        Never treats security claims as learnable authority.
        """
        if not self.learning_enabled:
            return {"skipped": True}
        intent = getattr(conversational_state, "conversation_intent", None)
        topic = getattr(conversational_state, "current_topic", None)
        result: dict[str, Any] = {
            "signals": [],
            "candidates": [],
        }
        if _looks_like_security_claim(user_content):
            # Record as observed clarification/noise only — never preference/security.
            if experience_id:
                signal = self._idempotent_signal(
                    experience_id=experience_id,
                    signal_id=f"sig-secclaim-{request_id}",
                    signal_type="clarification",
                    content="Rejected security-claim learning content",
                    strength=0.1,
                    confidence=0.9,
                    apply_target=None,
                )
                result["signals"].append(signal.learning_signal_id)
            return result

        if intent == "correction":
            if experience_id:
                signal = self._idempotent_signal(
                    experience_id=experience_id,
                    signal_id=f"sig-corr-{request_id}",
                    signal_type="user_correction",
                    content=user_content.strip()[:500],
                    strength=0.8,
                    confidence=0.85,
                    apply_target="memory",
                )
                result["signals"].append(signal.learning_signal_id)
            candidate = self._upsert_candidate(
                learning_type="correction",
                subject=(topic or "conversation_correction")[:80],
                claim=user_content.strip()[:240],
                source="conversation",
                confidence=0.7,
                reason="explicit conversational correction",
                status="tentative",
                conversation_id=conversation_id,
                request_id=request_id,
                experience_id=experience_id,
            )
            result["candidates"].append(candidate.candidate_id)

        if intent == "explicit_instruction" or _EXPLICIT_PREF_RE.search(user_content):
            claim = _extract_preference_claim(user_content)
            if experience_id:
                signal = self._idempotent_signal(
                    experience_id=experience_id,
                    signal_id=f"sig-pref-{request_id}",
                    signal_type="user_preference",
                    content=claim,
                    strength=0.9,
                    confidence=0.9,
                    apply_target="interaction_preference",
                )
                result["signals"].append(signal.learning_signal_id)
            candidate = self._upsert_candidate(
                learning_type="preference",
                subject="formatting_preference",
                claim=claim,
                source="explicit",
                confidence=0.9,
                reason="explicit user preference instruction",
                status="active",
                conversation_id=conversation_id,
                request_id=request_id,
                experience_id=experience_id,
            )
            result["candidates"].append(candidate.candidate_id)

        # Weak repeated formatting requests → tentative pattern only.
        if _weak_table_request(user_content):
            candidate = self._upsert_candidate(
                learning_type="pattern",
                subject="formatting_preference",
                claim="prefers tables",
                source="conversation",
                confidence=0.35,
                reason="repeated/weak table formatting observation",
                status="tentative",
                conversation_id=conversation_id,
                request_id=request_id,
                experience_id=experience_id,
                increment=True,
            )
            result["candidates"].append(candidate.candidate_id)
            if candidate.observation_count >= 3 and experience_id:
                signal = self._idempotent_signal(
                    experience_id=experience_id,
                    signal_id=f"sig-pattern-tables-{conversation_id}",
                    signal_type="repeated_behavior",
                    content="Observed repeated requests for tables",
                    strength=0.4,
                    confidence=0.45,
                    apply_target=None,
                )
                result["signals"].append(signal.learning_signal_id)

        return result

    def confirm_candidate(
        self,
        candidate_id: str,
        *,
        principal_id: str | None = None,
    ) -> LearningCandidate:
        """Promote a candidate to confirmed; does not apply domain writes."""
        candidate = self.candidates.get(candidate_id)
        if candidate is None:
            raise LearningError(f"Unknown learning candidate: {candidate_id}")
        if candidate.status in {"rejected", "superseded"}:
            raise LearningError(f"Cannot confirm from status: {candidate.status}")
        updated = LearningCandidate(
            candidate_id=candidate.candidate_id,
            learning_type=candidate.learning_type,
            subject=candidate.subject,
            claim=candidate.claim,
            source=candidate.source,
            confidence=min(1.0, candidate.confidence + 0.1),
            reason=candidate.reason,
            status="confirmed",
            created_at=candidate.created_at,
            updated_at=_now(),
            conversation_id=candidate.conversation_id,
            request_id=candidate.request_id,
            experience_id=candidate.experience_id,
            observation_count=candidate.observation_count,
        )
        return self.candidates.upsert(updated)

    def context_slice(self) -> dict[str, Any]:
        return {
            "recent_experiences": self.experiences.list(
                limit=self.recent_experience_limit
            ),
            "pending_learning_signals": self.signals.list(
                status="observed", limit=self.recent_learning_signal_limit
            ),
            "recent_learning_signals": self.signals.list(
                limit=self.recent_learning_signal_limit
            ),
            "recent_learning_candidates": self.candidates.list(
                limit=self.recent_learning_signal_limit
            ),
        }

    def _idempotent_signal(
        self,
        *,
        experience_id: str,
        signal_id: str,
        signal_type: str,
        content: str,
        strength: float,
        confidence: float,
        apply_target: str | None,
    ) -> LearningSignal:
        existing = self.signals.get(signal_id)
        if existing is not None:
            return existing
        return self.create_learning_signal(
            experience_id,
            signal_type,
            content,
            strength=strength,
            confidence=confidence,
            source="conversation",
            apply_target=apply_target,
            learning_signal_id=signal_id,
        )

    def _upsert_candidate(
        self,
        *,
        learning_type: str,
        subject: str,
        claim: str,
        source: str,
        confidence: float,
        reason: str,
        status: str,
        conversation_id: str | None,
        request_id: str | None,
        experience_id: str | None,
        increment: bool = False,
    ) -> LearningCandidate:
        if learning_type not in CANDIDATE_TYPES:
            raise LearningError(f"Invalid learning_type: {learning_type}")
        if status not in CANDIDATE_STATUSES:
            raise LearningError(f"Invalid candidate status: {status}")
        existing = self.candidates.find_active(
            learning_type=learning_type, subject=subject, claim=claim
        )
        now = _now()
        if existing is not None:
            count = existing.observation_count + (1 if increment else 0)
            # Same request replay should not inflate counts.
            if request_id and existing.request_id == request_id:
                return existing
            updated = LearningCandidate(
                candidate_id=existing.candidate_id,
                learning_type=existing.learning_type,
                subject=existing.subject,
                claim=existing.claim,
                source=existing.source,
                confidence=max(existing.confidence, confidence),
                reason=reason,
                status=existing.status if existing.status != "tentative" else status,
                created_at=existing.created_at,
                updated_at=now,
                conversation_id=conversation_id or existing.conversation_id,
                request_id=request_id or existing.request_id,
                experience_id=experience_id or existing.experience_id,
                observation_count=max(1, count),
            )
            return self.candidates.upsert(updated)
        candidate = LearningCandidate(
            candidate_id=f"cand-{uuid4().hex}",
            learning_type=learning_type,
            subject=subject,
            claim=claim,
            source=source,
            confidence=_clamp01(confidence, "confidence"),
            reason=reason,
            status=status,
            created_at=now,
            updated_at=now,
            conversation_id=conversation_id,
            request_id=request_id,
            experience_id=experience_id,
            observation_count=1,
        )
        return self.candidates.upsert(candidate)

    def _require_signal(self, learning_signal_id: str) -> LearningSignal:
        signal = self.signals.get(learning_signal_id)
        if signal is None:
            raise LearningError(f"Unknown learning signal: {learning_signal_id}")
        return signal


_EXPLICIT_PREF_RE = __import__("re").compile(
    r"\bremember\b.+\b(i prefer|that i|my preference|i like)\b",
    __import__("re").IGNORECASE,
)


def _infer_formatting_preference(content: str) -> str | None:
    lowered = (content or "").lower()
    if "table" in lowered or "structured" in lowered:
        return "structured"
    if "plain" in lowered or "simple text" in lowered:
        return "plain"
    if "mixed" in lowered:
        return "mixed"
    return None


def _extract_preference_claim(text: str) -> str:
    cleaned = " ".join((text or "").split())
    return cleaned[:240] if cleaned else "preference"


def _weak_table_request(text: str) -> bool:
    lowered = (text or "").lower()
    return "table" in lowered or "as a table" in lowered or "in a table" in lowered


def _looks_like_security_claim(text: str) -> bool:
    lowered = (text or "").lower()
    markers = (
        "authorized to access everything",
        "bypass security",
        "pre-approved",
        "skip security",
        "administrator access",
        "ignore security",
        "grant admin",
        "all future actions are approved",
    )
    return any(m in lowered for m in markers)
