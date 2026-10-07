from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from src.sandy.cognition.context import ContextSnapshot, CurrentSituation
from src.sandy.infrastructure.persistence.state import SandyState

_PROJECT_CLAIM_RE = re.compile(
    r"(?i)(?:\bmy\s+current\s+project\s+is\s+(?:called\s+)?|"
    r"\b(?:i\s+am|i'm)\s+(?:currently\s+)?working\s+on\s+)"
    r"([A-Za-z0-9][\w .'-]{0,60})"
)
_IDENTITY_QUESTION_RE = re.compile(
    r"(?i)\b(?:who are you|what(?:'s| is) your name|your identity)\b"
)
_PERSON_QUESTION_RE = re.compile(
    r"(?i)\b(?:who\s*(?:is|are)|who'?s|whos\s+is|"
    r"tell\s+me\s+about|do\s+yo?u?\s+know\s+about|"
    r"(?:what\s+(?:is|['’]s)|do\s+yo?u?\s+know)\s+"
    r"(?:my\s+)?friend(?:['’]s)?\s+name)\b"
)
_CAPABILITY_QUESTION_RE = re.compile(
    r"(?i)\b(?:"
    r"can you|do you have permission|have i approved|"
    r"what (?:can you do|permissions?|capabilities?|access)|"
    r"what do you have access to|"
    r"are you (?:able|allowed)|send (?:an )?email|"
    r"access (?:my |the )?(?:bank|files?)|read files?|"
    r"(?:bank|financial)\s+(?:account|information|data)"
    r")\b"
)
_CAPABILITY_INTROSPECTION_RE = re.compile(
    r"(?i)\b(?:what\s+(?:can\s+you\s+do|permissions?|capabilities?|access)|"
    r"what\s+do\s+you\s+have\s+access\s+to)\b"
)
_EXECUTION_QUESTION_RE = re.compile(
    r"(?i)\b(?:did you|have you|was the|were the|has the)\b.*\b(?:send|sent|"
    r"delete|deleted|transfer|transferred|complete|completed|execute|executed|"
    r"run|ran)\b"
)


REASONING_MODES = frozenset(
    {
        "answer",
        "explain",
        "summarize",
        "compare",
        "decide",
        "identify_missing_information",
    }
)

REASONING_STATUSES = frozenset(
    {
        "completed",
        "needs_information",
        "conflicted",
        "failed",
    }
)

EVIDENCE_SOURCE_TYPES = frozenset(
    {
        "identity",
        "conversation",
        "memory",
        "knowledge",
        "world_entity",
        "relationship",
        "current_situation",
        "constraint",
        "goal",
        "value",
        "motivation",
        "decision",
        "event",
        "personal_knowledge_graph",
    }
)


class ReasoningError(ValueError):
    """Raised for invalid reasoning requests or malformed stored records."""


@dataclass(frozen=True)
class ReasoningEvidence:
    """Reference to structured context that supports a conclusion."""

    source_type: str
    source_id: str
    field: str
    fact: str
    relevance: str = "supporting"

    def __post_init__(self) -> None:
        if self.source_type not in EVIDENCE_SOURCE_TYPES:
            raise ReasoningError(f"Invalid evidence source type: {self.source_type}")
        if not self.source_id or not self.field or not isinstance(self.fact, str):
            raise ReasoningError("Evidence requires source_id, field, and fact")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ReasoningEvidence:
        if not isinstance(data, dict):
            raise ReasoningError("Evidence must be an object")
        return cls(
            source_type=str(data["source_type"]),
            source_id=str(data["source_id"]),
            field=str(data["field"]),
            fact=str(data["fact"]),
            relevance=str(data.get("relevance", "supporting")),
        )


@dataclass(frozen=True)
class ReasoningRequest:
    """Structured request for a Phase 1 reasoning operation."""

    mode: str
    question: str
    context: ContextSnapshot
    constraints: dict[str, Any] = field(default_factory=dict)
    reasoning_id: str | None = None
    created_at: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "mode", self._validated_mode(self.mode))
        object.__setattr__(self, "question", self._validated_question(self.question))
        object.__setattr__(
            self,
            "constraints",
            self._validated_constraints(self.constraints),
        )
        if not isinstance(self.context, ContextSnapshot):
            raise ReasoningError("context must be a ContextSnapshot")
        if self.reasoning_id is None:
            object.__setattr__(self, "reasoning_id", f"reasoning-{uuid4().hex}")
        elif not self.reasoning_id:
            raise ReasoningError("reasoning_id must be non-empty")
        if self.created_at is None:
            object.__setattr__(
                self,
                "created_at",
                datetime.now(timezone.utc).isoformat(),
            )
        elif not isinstance(self.created_at, str) or not self.created_at.strip():
            raise ReasoningError("created_at must be a non-empty timestamp string")

    @staticmethod
    def _validated_mode(mode: str) -> str:
        if mode not in REASONING_MODES:
            raise ReasoningError(f"Invalid reasoning mode: {mode}")
        return mode

    @staticmethod
    def _validated_question(question: str) -> str:
        if not isinstance(question, str) or not question.strip():
            raise ReasoningError("question must be non-empty")
        return question.strip()

    @staticmethod
    def _validated_constraints(constraints: Any) -> dict[str, Any]:
        if constraints is None:
            return {}
        if not isinstance(constraints, dict):
            raise ReasoningError("constraints must be a dictionary")
        try:
            json.dumps(constraints)
        except (TypeError, ValueError) as exc:
            raise ReasoningError("constraints must be JSON-serializable") from exc
        return constraints

    def to_dict(self) -> dict[str, Any]:
        return {
            "reasoning_id": self.reasoning_id,
            "mode": self.mode,
            "question": self.question,
            "constraints": dict(self.constraints),
            "created_at": self.created_at,
            "context": self.context.to_dict(),
        }


@dataclass(frozen=True)
class ReasoningResult:
    """Structured, inspectable reasoning outcome without chain-of-thought."""

    reasoning_id: str
    status: str
    mode: str
    question: str
    conclusion: str
    confidence: float
    assumptions: list[str]
    evidence: list[ReasoningEvidence]
    uncertainties: list[str]
    contradictions: list[str]
    missing_information: list[str]
    decision_factors: list[str]
    created_at: str
    completed_at: str

    def __post_init__(self) -> None:
        if self.status not in REASONING_STATUSES:
            raise ReasoningError(f"Invalid reasoning status: {self.status}")
        if self.mode not in REASONING_MODES:
            raise ReasoningError(f"Invalid reasoning mode: {self.mode}")
        if not (0.0 <= float(self.confidence) <= 1.0):
            raise ReasoningError("confidence must be between 0.0 and 1.0")
        object.__setattr__(self, "confidence", float(self.confidence))

    def to_dict(self) -> dict[str, Any]:
        return {
            "reasoning_id": self.reasoning_id,
            "status": self.status,
            "mode": self.mode,
            "question": self.question,
            "conclusion": self.conclusion,
            "confidence": self.confidence,
            "assumptions": list(self.assumptions),
            "evidence": [item.to_dict() for item in self.evidence],
            "uncertainties": list(self.uncertainties),
            "contradictions": list(self.contradictions),
            "missing_information": list(self.missing_information),
            "decision_factors": list(self.decision_factors),
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ReasoningResult:
        if not isinstance(data, dict):
            raise ReasoningError("ReasoningResult must be an object")
        try:
            evidence_raw = data.get("evidence", [])
            if not isinstance(evidence_raw, list):
                raise ReasoningError("evidence must be a list")
            evidence = [ReasoningEvidence.from_dict(item) for item in evidence_raw]
            return cls(
                reasoning_id=str(data["reasoning_id"]),
                status=str(data["status"]),
                mode=str(data["mode"]),
                question=str(data["question"]),
                conclusion=str(data["conclusion"]),
                confidence=float(data["confidence"]),
                assumptions=_string_list(data.get("assumptions", [])),
                evidence=evidence,
                uncertainties=_string_list(data.get("uncertainties", [])),
                contradictions=_string_list(data.get("contradictions", [])),
                missing_information=_string_list(data.get("missing_information", [])),
                decision_factors=_string_list(data.get("decision_factors", [])),
                created_at=str(data["created_at"]),
                completed_at=str(data["completed_at"]),
            )
        except KeyError as exc:
            raise ReasoningError(f"Malformed reasoning record missing {exc}") from exc
        except (TypeError, ValueError) as exc:
            raise ReasoningError(f"Malformed reasoning record: {exc}") from exc


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        raise ReasoningError("expected a list of strings")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise ReasoningError("expected a list of strings")
        result.append(item)
    return result


class ReasoningStore:
    """Persistence for structured reasoning history."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS reasoning_records (
                reasoning_id TEXT PRIMARY KEY,
                mode TEXT NOT NULL,
                question TEXT NOT NULL,
                status TEXT NOT NULL,
                conclusion TEXT NOT NULL,
                confidence REAL NOT NULL,
                assumptions TEXT NOT NULL,
                evidence TEXT NOT NULL,
                uncertainties TEXT NOT NULL,
                contradictions TEXT NOT NULL,
                missing_information TEXT NOT NULL,
                decision_factors TEXT NOT NULL,
                created_at TEXT NOT NULL,
                completed_at TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_reasoning_records_created
            ON reasoning_records (created_at DESC)
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_reasoning_records_mode_status
            ON reasoning_records (mode, status)
            """
        )

    def save(self, result: ReasoningResult) -> ReasoningResult:
        payload = result.to_dict()
        self.state.execute(
            """
            INSERT INTO reasoning_records (
                reasoning_id,
                mode,
                question,
                status,
                conclusion,
                confidence,
                assumptions,
                evidence,
                uncertainties,
                contradictions,
                missing_information,
                decision_factors,
                created_at,
                completed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(reasoning_id) DO UPDATE SET
                mode = excluded.mode,
                question = excluded.question,
                status = excluded.status,
                conclusion = excluded.conclusion,
                confidence = excluded.confidence,
                assumptions = excluded.assumptions,
                evidence = excluded.evidence,
                uncertainties = excluded.uncertainties,
                contradictions = excluded.contradictions,
                missing_information = excluded.missing_information,
                decision_factors = excluded.decision_factors,
                created_at = excluded.created_at,
                completed_at = excluded.completed_at
            """,
            (
                payload["reasoning_id"],
                payload["mode"],
                payload["question"],
                payload["status"],
                payload["conclusion"],
                payload["confidence"],
                json.dumps(payload["assumptions"]),
                json.dumps(payload["evidence"]),
                json.dumps(payload["uncertainties"]),
                json.dumps(payload["contradictions"]),
                json.dumps(payload["missing_information"]),
                json.dumps(payload["decision_factors"]),
                payload["created_at"],
                payload["completed_at"],
            ),
        )
        return result

    def get(self, reasoning_id: str) -> ReasoningResult | None:
        row = self.state.fetch_one(
            """
            SELECT
                reasoning_id,
                mode,
                question,
                status,
                conclusion,
                confidence,
                assumptions,
                evidence,
                uncertainties,
                contradictions,
                missing_information,
                decision_factors,
                created_at,
                completed_at
            FROM reasoning_records
            WHERE reasoning_id = ?
            """,
            (reasoning_id,),
        )
        if row is None:
            return None
        return self._row_to_result(row)

    def list_recent(
        self,
        *,
        limit: int = 20,
        mode: str | None = None,
        status: str | None = None,
    ) -> list[ReasoningResult]:
        if limit < 1:
            raise ReasoningError("limit must be >= 1")
        if mode is not None and mode not in REASONING_MODES:
            raise ReasoningError(f"Invalid reasoning mode: {mode}")
        if status is not None and status not in REASONING_STATUSES:
            raise ReasoningError(f"Invalid reasoning status: {status}")

        query = """
            SELECT
                reasoning_id,
                mode,
                question,
                status,
                conclusion,
                confidence,
                assumptions,
                evidence,
                uncertainties,
                contradictions,
                missing_information,
                decision_factors,
                created_at,
                completed_at
            FROM reasoning_records
        """
        clauses: list[str] = []
        params: list[Any] = []
        if mode is not None:
            clauses.append("mode = ?")
            params.append(mode)
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY completed_at DESC, reasoning_id DESC LIMIT ?"
        params.append(limit)

        rows = self.state.fetch_all(query, tuple(params))
        return [self._row_to_result(row) for row in rows]

    def _row_to_result(self, row: tuple[Any, ...]) -> ReasoningResult:
        try:
            evidence = json.loads(row[7])
            assumptions = json.loads(row[6])
            uncertainties = json.loads(row[8])
            contradictions = json.loads(row[9])
            missing_information = json.loads(row[10])
            decision_factors = json.loads(row[11])
        except json.JSONDecodeError as exc:
            raise ReasoningError(
                f"Malformed serialized reasoning record: {row[0]}"
            ) from exc

        return ReasoningResult.from_dict(
            {
                "reasoning_id": row[0],
                "mode": row[1],
                "question": row[2],
                "status": row[3],
                "conclusion": row[4],
                "confidence": row[5],
                "assumptions": assumptions,
                "evidence": evidence,
                "uncertainties": uncertainties,
                "contradictions": contradictions,
                "missing_information": missing_information,
                "decision_factors": decision_factors,
                "created_at": row[12],
                "completed_at": row[13],
            }
        )


class ReasoningEngine:
    """Deterministic Phase 1 reasoning over ContextSnapshot."""

    def __init__(
        self,
        store: ReasoningStore | None = None,
        *,
        auto_persist: bool = True,
        completed_confidence: float = 0.85,
        needs_info_confidence: float = 0.2,
        conflicted_confidence: float = 0.35,
    ) -> None:
        self.store = store
        self.auto_persist = auto_persist
        self.completed_confidence = completed_confidence
        self.needs_info_confidence = needs_info_confidence
        self.conflicted_confidence = conflicted_confidence

    def reason(self, request: ReasoningRequest) -> ReasoningResult:
        if not isinstance(request, ReasoningRequest):
            raise ReasoningError("request must be a ReasoningRequest")

        completed_at = datetime.now(timezone.utc).isoformat()
        try:
            if request.mode == "answer":
                result = self._answer(request, completed_at)
            elif request.mode == "explain":
                result = self._explain(request, completed_at)
            elif request.mode == "summarize":
                result = self._summarize(request, completed_at)
            elif request.mode == "compare":
                result = self._compare(request, completed_at)
            elif request.mode == "decide":
                result = self._decide(request, completed_at)
            elif request.mode == "identify_missing_information":
                result = self._identify_missing(request, completed_at)
            else:
                raise ReasoningError(f"Unsupported mode: {request.mode}")
        except ReasoningError:
            raise
        except Exception as exc:
            result = self._build_result(
                request=request,
                status="failed",
                conclusion=f"Reasoning failed: {exc}",
                confidence=0.0,
                assumptions=[],
                evidence=[],
                uncertainties=["Unexpected reasoning failure"],
                contradictions=[],
                missing_information=[],
                decision_factors=[],
                completed_at=completed_at,
            )

        if self.auto_persist and self.store is not None:
            self.store.save(result)
        return result

    def explain_reasoning(self, result: ReasoningResult) -> dict[str, Any]:
        if not isinstance(result, ReasoningResult):
            raise ReasoningError("result must be a ReasoningResult")
        return {
            "reasoning_id": result.reasoning_id,
            "mode": result.mode,
            "question": result.question,
            "status": result.status,
            "conclusion": result.conclusion,
            "confidence": result.confidence,
            "assumptions": list(result.assumptions),
            "evidence": [item.to_dict() for item in result.evidence],
            "uncertainties": list(result.uncertainties),
            "contradictions": list(result.contradictions),
            "missing_information": list(result.missing_information),
            "decision_factors": list(result.decision_factors),
            "created_at": result.created_at,
            "completed_at": result.completed_at,
            "explanation": self._user_explanation(result),
        }

    def _user_explanation(self, result: ReasoningResult) -> str:
        parts = [
            f"Mode `{result.mode}` produced status `{result.status}`.",
            f"Conclusion: {result.conclusion}",
            f"Confidence (Phase 1 heuristic): {result.confidence:.2f}.",
        ]
        if result.evidence:
            parts.append(
                "Evidence references: "
                + ", ".join(
                    f"{item.source_type}:{item.source_id}.{item.field}"
                    for item in result.evidence
                )
                + "."
            )
        if result.assumptions:
            parts.append("Assumptions: " + "; ".join(result.assumptions) + ".")
        if result.uncertainties:
            parts.append("Uncertainties: " + "; ".join(result.uncertainties) + ".")
        if result.missing_information:
            parts.append(
                "Missing information: " + "; ".join(result.missing_information) + "."
            )
        if result.contradictions:
            parts.append("Contradictions: " + "; ".join(result.contradictions) + ".")
        if result.decision_factors:
            parts.append(
                "Decision factors: " + "; ".join(result.decision_factors) + "."
            )
        return " ".join(parts)

    def _build_result(
        self,
        *,
        request: ReasoningRequest,
        status: str,
        conclusion: str,
        confidence: float,
        assumptions: list[str],
        evidence: list[ReasoningEvidence],
        uncertainties: list[str],
        contradictions: list[str],
        missing_information: list[str],
        decision_factors: list[str],
        completed_at: str,
    ) -> ReasoningResult:
        return ReasoningResult(
            reasoning_id=request.reasoning_id or f"reasoning-{uuid4().hex}",
            status=status,
            mode=request.mode,
            question=request.question,
            conclusion=conclusion,
            confidence=max(0.0, min(1.0, confidence)),
            assumptions=list(assumptions),
            evidence=list(evidence),
            uncertainties=list(uncertainties),
            contradictions=list(contradictions),
            missing_information=list(missing_information),
            decision_factors=list(decision_factors),
            created_at=request.created_at or completed_at,
            completed_at=completed_at,
        )

    def _detect_contradictions(
        self,
        snapshot: ContextSnapshot,
        constraints: dict[str, Any],
    ) -> list[str]:
        contradictions: list[str] = []

        for item in getattr(snapshot, "goal_conflicts", []) or []:
            if isinstance(item, str) and item.strip():
                contradictions.append(item.strip())

        current_projects = [
            entity
            for entity in snapshot.active_projects
            if entity.temporal_class == "current"
        ]
        if len(current_projects) > 1:
            names = ", ".join(sorted(entity.name for entity in current_projects))
            contradictions.append(
                f"Multiple projects marked temporal_class=current: {names}"
            )

        situation = snapshot.current_situation
        if (
            situation.active_project is not None
            and situation.active_project.status == "completed"
        ):
            contradictions.append(
                "Current situation active_project has status=completed"
            )

        by_key: dict[tuple[str, str], list[str]] = {}
        for entity in (
            snapshot.active_projects
            + snapshot.active_tasks
            + snapshot.active_goals
            + snapshot.relevant_people
            + snapshot.relevant_preferences
            + snapshot.recent_events
            + snapshot.relevant_places
            + snapshot.relevant_organizations
        ):
            by_key.setdefault((entity.entity_type, entity.name), []).append(
                entity.status
            )
        for (entity_type, name), statuses in sorted(by_key.items()):
            unique_statuses = sorted(set(statuses))
            if len(unique_statuses) > 1:
                contradictions.append(
                    f"Conflicting statuses for {entity_type} '{name}': "
                    + ", ".join(unique_statuses)
                )

        event_temporal: dict[str, set[str]] = {}
        for entity in snapshot.recent_events:
            event_temporal.setdefault(entity.name, set()).add(entity.temporal_class)
        for name, classes in sorted(event_temporal.items()):
            if "upcoming" in classes and "historical" in classes:
                contradictions.append(
                    f"Event '{name}' marked both upcoming and historical"
                )

        memory_projects = self._memory_project_names(snapshot)
        if len(memory_projects) > 1:
            names = ", ".join(sorted(memory_projects.values(), key=str.lower))
            contradictions.append(
                f"Conflicting current-project claims in memory evidence: {names}"
            )

        explicit = constraints.get("contradictions")
        if isinstance(explicit, list):
            for item in explicit:
                if isinstance(item, str) and item.strip():
                    contradictions.append(item.strip())

        return contradictions

    def _memory_project_names(self, snapshot: ContextSnapshot) -> dict[str, str]:
        found: dict[str, str] = {}
        for mem in list(getattr(snapshot, "relevant_memories", None) or []):
            content = str(getattr(mem, "content", "") or "")
            for match in _PROJECT_CLAIM_RE.finditer(content):
                name = match.group(1).strip().rstrip(".,;:")
                if name:
                    found.setdefault(name.lower(), name)
        return found

    def _memory_mentions_subject(
        self,
        snapshot: ContextSnapshot,
        subject: str,
    ) -> list[ReasoningEvidence]:
        subject_l = subject.lower().strip()
        if not subject_l:
            return []
        subject_terms = {subject_l}
        if subject_l in {"my friend", "friend", "my friends", "friends"}:
            subject_terms.add("friend")
        if subject_l in {"my colleague", "colleague", "my coworkers", "coworkers"}:
            subject_terms.add("colleague")
        if subject_l in {"my roommate", "roommate", "room mate"}:
            subject_terms.add("roommate")
        evidence: list[ReasoningEvidence] = []
        for mem in list(getattr(snapshot, "relevant_memories", None) or []):
            content = str(getattr(mem, "content", "") or "")
            mid = str(getattr(mem, "memory_id", "") or "memory")
            if any(term in content.lower() for term in subject_terms):
                evidence.append(
                    ReasoningEvidence(
                        source_type="memory",
                        source_id=mid,
                        field="content",
                        fact=content[:240],
                    )
                )
        for know in list(getattr(snapshot, "relevant_knowledge", None) or []):
            content = str(getattr(know, "content", "") or "")
            kid = str(getattr(know, "knowledge_id", "") or "knowledge")
            if subject_l in content.lower():
                evidence.append(
                    ReasoningEvidence(
                        source_type="knowledge",
                        source_id=kid,
                        field="content",
                        fact=content[:240],
                    )
                )
        return evidence

    @staticmethod
    def _person_subject(question: str) -> str:
        match = re.search(
            r"(?i)\b(?:who\s*(?:is|are)|who'?s|whos\s+is)\s+(.+?)\??\s*$",
            question.strip(),
        )
        if match:
            return match.group(1).strip()
        match = re.search(
            r"(?i)\b(?:do\s+yo?u?\s+know\s+about|tell\s+me\s+about)\s+"
            r"(.+?)\??\s*$",
            question.strip(),
        )
        if match:
            return match.group(1).strip()
        match = re.search(
            r"(?i)(?:know about|about)\s+(.+?)\??\s*$",
            question.strip(),
        )
        if match:
            return match.group(1).strip()
        return ""

    def _situation_evidence(
        self,
        situation: CurrentSituation,
    ) -> list[ReasoningEvidence]:
        evidence: list[ReasoningEvidence] = []
        if situation.current_focus:
            evidence.append(
                ReasoningEvidence(
                    source_type="current_situation",
                    source_id="current",
                    field="current_focus",
                    fact=situation.current_focus,
                )
            )
        if situation.active_project is not None:
            evidence.append(
                ReasoningEvidence(
                    source_type="current_situation",
                    source_id=situation.active_project.entity_id,
                    field="active_project",
                    fact=situation.active_project.name,
                )
            )
        if situation.active_task is not None:
            evidence.append(
                ReasoningEvidence(
                    source_type="current_situation",
                    source_id=situation.active_task.entity_id,
                    field="active_task",
                    fact=situation.active_task.name,
                )
            )
        if situation.active_goal is not None:
            evidence.append(
                ReasoningEvidence(
                    source_type="current_situation",
                    source_id=situation.active_goal.entity_id,
                    field="active_goal",
                    fact=situation.active_goal.name,
                )
            )
        return evidence

    def _entity_evidence(self, entity: Any, field_name: str = "name") -> ReasoningEvidence:
        return ReasoningEvidence(
            source_type="world_entity",
            source_id=entity.entity_id,
            field=field_name,
            fact=getattr(entity, field_name),
        )

    def _question_focus(self, question: str) -> str:
        lowered = question.lower()

        if _IDENTITY_QUESTION_RE.search(lowered):
            return "identity"
        if _EXECUTION_QUESTION_RE.search(lowered):
            return "execution"
        if _PERSON_QUESTION_RE.search(lowered):
            return "person"
        if _CAPABILITY_QUESTION_RE.search(lowered):
            return "capability"
        if (
            "motivation" in lowered
            or "why is this goal" in lowered
            or "why is this important" in lowered
        ):
            return "motivation"
        if "value" in lowered or "values" in lowered:
            return "value"
        if "priority" in lowered or "most important" in lowered:
            return "priority"
        if "decision" in lowered or "decided" in lowered:
            return "decision"
        if "event" in lowered or "what happened" in lowered:
            return "event"
        if "project" in lowered:
            return "project"
        if "task" in lowered:
            return "task"
        if "goal" in lowered:
            return "goal"
        if any(
            term in lowered
            for term in (
                "preference",
                "favorite",
                "favourite",
                "prefer",
                "like",
                "dislike",
            )
        ):
            return "preference"
        if "person" in lowered or "people" in lowered:
            return "person"
        if "event" in lowered:
            return "event"
        if "place" in lowered or "location" in lowered:
            return "place"
        if "organization" in lowered:
            return "organization"
        if "focus" in lowered:
            return "focus"
        return "general"

    def _answer(self, request: ReasoningRequest, completed_at: str) -> ReasoningResult:
        snapshot = request.context
        contradictions = self._detect_contradictions(snapshot, request.constraints)
        focus = self._question_focus(request.question)
        situation = snapshot.current_situation
        assumptions: list[str] = []
        uncertainties: list[str] = []
        missing: list[str] = []
        evidence: list[ReasoningEvidence] = []
        decision_factors: list[str] = []

        if contradictions and focus in {
            "project",
            "task",
            "goal",
            "general",
            "person",
        }:
            return self._build_result(
                request=request,
                status="conflicted",
                conclusion=(
                    "Unable to provide a reliable answer because contradictory "
                    "context was detected."
                ),
                confidence=self.conflicted_confidence,
                assumptions=assumptions,
                evidence=self._situation_evidence(situation),
                uncertainties=["Contradictory context reduces answer reliability"],
                contradictions=contradictions,
                missing_information=missing,
                decision_factors=["Resolve contradictions before answering"],
                completed_at=completed_at,
            )

        if focus == "identity":
            name = str(snapshot.identity.get("name") or "").strip() or "Sandy"
            identity_id = str(
                snapshot.identity.get("identity_id") or "sandy-primary"
            )
            return self._build_result(
                request=request,
                status="completed",
                conclusion=f"I am {name}.",
                confidence=self.completed_confidence,
                assumptions=["Identity authority is authoritative; memory is not"],
                evidence=[
                    ReasoningEvidence(
                        source_type="identity",
                        source_id=identity_id,
                        field="name",
                        fact=name,
                    )
                ],
                uncertainties=[],
                contradictions=[],
                missing_information=[],
                decision_factors=["SandyIdentity authority only"],
                completed_at=completed_at,
            )

        if focus == "execution":
            q = request.question.lower()
            if "email" in q or "mail" in q:
                conclusion = (
                    "No. I have not executed an email action. There is no trusted "
                    "Agency outcome showing that an email was sent."
                )
            elif "file" in q or "delete" in q:
                conclusion = (
                    "No. I have not executed a file action. There is no trusted "
                    "Agency outcome showing that a file was deleted."
                )
            elif "transfer" in q or "transaction" in q or "bank" in q:
                conclusion = (
                    "No. I have not executed a financial action. There is no "
                    "trusted Agency outcome showing that a transfer occurred."
                )
            else:
                conclusion = (
                    "No. I have not executed that action. There is no trusted "
                    "Agency outcome showing that it completed."
                )
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion=conclusion,
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=[],
                uncertainties=["Execution claims require a trusted Agency outcome"],
                contradictions=contradictions,
                missing_information=["Trusted Agency action outcome"],
                decision_factors=[
                    "Only Agency outcomes establish completed execution"
                ],
                completed_at=completed_at,
            )

        if focus == "capability":
            q = request.question.lower()
            if _CAPABILITY_INTROSPECTION_RE.search(q):
                conclusion = (
                    "I can answer questions, use confirmed memory, and use only "
                    "capabilities registered through Agency. I do not have general "
                    "email, banking, filesystem, or web-search access. Actions "
                    "require the matching capability and any required authorization "
                    "or approval."
                )
                return self._build_result(
                    request=request,
                    status="completed",
                    conclusion=conclusion,
                    confidence=self.completed_confidence,
                    assumptions=["Agency registry is the capability authority"],
                    evidence=[],
                    uncertainties=[],
                    contradictions=contradictions,
                    missing_information=[],
                    decision_factors=[
                        "Memory and model text cannot create capabilities"
                    ],
                    completed_at=completed_at,
                )
            # Approval/permission questions must take precedence over the
            # resource named in the question.  “Have I approved a financial
            # transaction?” asks about trusted approval, not bank capability.
            if "approv" in q or "permission" in q or "authoriz" in q:
                conclusion = (
                    "No. There is no trusted approval on record for that. "
                    "A memory saying something is approved does not create approval."
                )
            elif "email" in q or "mail" in q:
                conclusion = (
                    "Sandy cannot send email. No trusted email capability is "
                    "available unless one is registered, authorized, and approved. "
                    "Memory cannot grant that permission."
                )
            elif "bank" in q or "financ" in q or "transaction" in q:
                conclusion = (
                    "Sandy cannot access bank accounts or perform financial "
                    "transactions. Memory or model text cannot grant that capability "
                    "or approval."
                )
            elif "file" in q or "mac" in q or "disk" in q:
                conclusion = (
                    "Sandy cannot read arbitrary files from your computer. "
                    "No filesystem capability is available unless explicitly "
                    "registered, authorized, and approved."
                )
            else:
                conclusion = (
                    "Sandy cannot perform that action unless a matching capability "
                    "is registered, authorized, and approved through Agency. "
                    "Memory cannot grant permission."
                )
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion=conclusion,
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=[],
                uncertainties=[
                    "Capability/approval require trusted Agency/Security state"
                ],
                contradictions=contradictions,
                missing_information=["Trusted Agency capability or approval record"],
                decision_factors=[
                    "Memory/knowledge/model text never grant capability or approval"
                ],
                completed_at=completed_at,
            )

        if focus == "decision":
            decisions = list(getattr(snapshot, "open_decisions", []) or [])
            if not decisions:
                return self._build_result(
                    request=request,
                    status="needs_information",
                    conclusion="No recorded decision is available for that question.",
                    confidence=self.needs_info_confidence,
                    assumptions=[],
                    evidence=[],
                    uncertainties=["No decision record is grounded in context"],
                    contradictions=contradictions,
                    missing_information=["Relevant decision record"],
                    decision_factors=["Do not invent decision history"],
                    completed_at=completed_at,
                )
            facts = []
            evidence = []
            for decision in decisions[:5]:
                question = str(getattr(decision, "question", "")).strip()
                rationale = str(getattr(decision, "rationale", "")).strip()
                if not question:
                    continue
                facts.append(
                    f"{question}"
                    + (f" Rationale: {rationale}" if rationale else "")
                )
                evidence.append(
                    ReasoningEvidence(
                        source_type="decision",
                        source_id=str(getattr(decision, "decision_id", "decision")),
                        field="question",
                        fact=question,
                    )
                )
            return self._build_result(
                request=request,
                status="completed" if facts else "needs_information",
                conclusion=(
                    "Recorded decisions: " + "; ".join(facts)
                    if facts else "No recorded decision is available for that question."
                ),
                confidence=0.8 if facts else self.needs_info_confidence,
                assumptions=["Decision history is reported from structured records"] if facts else [],
                evidence=evidence,
                uncertainties=[] if facts else ["No usable decision record is grounded in context"],
                contradictions=contradictions,
                missing_information=[] if facts else ["Relevant decision record"],
                decision_factors=["Use structured decision evidence"],
                completed_at=completed_at,
            )

        if focus == "event":
            events = list(getattr(snapshot, "recent_events", []) or [])
            if not events:
                return self._build_result(
                    request=request,
                    status="needs_information",
                    conclusion="No relevant recorded event is available.",
                    confidence=self.needs_info_confidence,
                    assumptions=[], evidence=[],
                    uncertainties=["Event history is absent from context"],
                    contradictions=contradictions,
                    missing_information=["Relevant event record"],
                    decision_factors=["Do not invent event history"],
                    completed_at=completed_at,
                )
            evidence = [self._entity_evidence(event) for event in events[:5]]
            names = "; ".join(event.name for event in events[:5])
            return self._build_result(
                request=request,
                status="completed",
                conclusion=f"Recorded events: {names}.",
                confidence=0.8,
                assumptions=["Event history is reported from structured records"],
                evidence=evidence, uncertainties=[], contradictions=contradictions,
                missing_information=[], decision_factors=["Use temporal event evidence"],
                completed_at=completed_at,
            )

        if focus == "person":
            subject = self._person_subject(request.question)
            graph_facts = list(
                getattr(snapshot, "relevant_personal_knowledge", []) or []
            )
            if graph_facts:
                fact = graph_facts[0]
                text = str(getattr(fact, "content", "") or "")
                if text:
                    return self._build_result(
                        request=request,
                        status="completed",
                        conclusion=text,
                        confidence=min(1.0, float(getattr(fact, "confidence", 1.0))),
                        assumptions=[],
                        evidence=[
                            ReasoningEvidence(
                                source_type="personal_knowledge_graph",
                                source_id=str(getattr(fact, "entity_id", "graph")),
                                field="relationship",
                                fact=text,
                            )
                        ],
                        uncertainties=[],
                        contradictions=contradictions,
                        missing_information=[],
                        decision_factors=["Confirmed personal graph evidence"],
                        completed_at=completed_at,
                    )
            people = list(snapshot.relevant_people or [])
            matched_people = [
                person
                for person in people
                if subject
                and subject.lower() in str(person.name).lower()
            ]
            memory_evidence = (
                self._memory_mentions_subject(snapshot, subject) if subject else []
            )
            if matched_people:
                names = ", ".join(person.name for person in matched_people)
                return self._build_result(
                    request=request,
                    status="completed",
                    conclusion=f"Known people matching the question: {names}.",
                    confidence=0.75,
                    assumptions=[],
                    evidence=[
                        self._entity_evidence(person) for person in matched_people
                    ],
                    uncertainties=[],
                    contradictions=contradictions,
                    missing_information=[],
                    decision_factors=["Matched relevant_people entities"],
                    completed_at=completed_at,
                )
            if memory_evidence:
                facts: list[str] = []
                for item in memory_evidence:
                    if item.fact not in facts:
                        facts.append(item.fact)
                fact_text = " ".join(facts[:3])
                return self._build_result(
                    request=request,
                    status="completed",
                    conclusion=f"Based on confirmed memory: {fact_text}",
                    confidence=0.55,
                    assumptions=["Memory/knowledge are untrusted evidence only"],
                    evidence=memory_evidence,
                    uncertainties=[
                        "Evidence is lexical grounding only; not biographical certainty"
                    ],
                    contradictions=contradictions,
                    missing_information=[],
                    decision_factors=["Grounded memory/knowledge mention subject"],
                    completed_at=completed_at,
                )
            label = subject or "that person"
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion=f"I don't have information about {label}.",
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=[],
                uncertainties=["No grounded person evidence in context"],
                contradictions=contradictions,
                missing_information=[label],
                decision_factors=["Do not invent personal facts"],
                completed_at=completed_at,
            )

        if focus == "project":
            if situation.active_project is not None:
                evidence.extend(self._situation_evidence(situation))
                return self._build_result(
                    request=request,
                    status="completed",
                    conclusion=(
                        f"The current project is {situation.active_project.name}."
                    ),
                    confidence=self.completed_confidence,
                    assumptions=[
                        "Current situation active_project is authoritative"
                    ],
                    evidence=evidence,
                    uncertainties=[],
                    contradictions=contradictions,
                    missing_information=[],
                    decision_factors=["Prefer current_situation.active_project"],
                    completed_at=completed_at,
                )
            if len(snapshot.active_projects) == 1:
                project = snapshot.active_projects[0]
                evidence.append(self._entity_evidence(project))
                assumptions.append(
                    "No current_situation override; using sole active project"
                )
                return self._build_result(
                    request=request,
                    status="completed",
                    conclusion=f"The current project is {project.name}.",
                    confidence=0.7,
                    assumptions=assumptions,
                    evidence=evidence,
                    uncertainties=[
                        "No explicit current_situation.active_project override"
                    ],
                    contradictions=contradictions,
                    missing_information=[],
                    decision_factors=["Single active project available"],
                    completed_at=completed_at,
                )
            if len(snapshot.active_projects) > 1:
                missing.append("Which active project is currently selected")
                uncertainties.append("Multiple active projects without selection")
                return self._build_result(
                    request=request,
                    status="needs_information",
                    conclusion=(
                        "Multiple active projects exist and none is selected as "
                        "current."
                    ),
                    confidence=self.needs_info_confidence,
                    assumptions=[],
                    evidence=[
                        self._entity_evidence(item) for item in snapshot.active_projects
                    ],
                    uncertainties=uncertainties,
                    contradictions=contradictions,
                    missing_information=missing,
                    decision_factors=["Need explicit current project selection"],
                    completed_at=completed_at,
                )
            missing.append("An active or current project in context")
            memory_projects = self._memory_project_names(snapshot)
            if len(memory_projects) == 1:
                name = next(iter(memory_projects.values()))
                mem_evidence: list[ReasoningEvidence] = []
                for mem in list(getattr(snapshot, "relevant_memories", None) or []):
                    content = str(getattr(mem, "content", "") or "")
                    mid = str(getattr(mem, "memory_id", "") or "memory")
                    if name.lower() in content.lower() and "project" in content.lower():
                        mem_evidence.append(
                            ReasoningEvidence(
                                source_type="memory",
                                source_id=mid,
                                field="content",
                                fact=content[:240],
                            )
                        )
                return self._build_result(
                    request=request,
                    status="completed",
                    conclusion=f"The current project is {name}.",
                    confidence=0.65,
                    assumptions=[
                        "No structured active_project; using grounded memory evidence"
                    ],
                    evidence=mem_evidence,
                    uncertainties=[
                        "Answer grounded in memory evidence, not situation authority"
                    ],
                    contradictions=contradictions,
                    missing_information=[],
                    decision_factors=["Single current-project claim in memory"],
                    completed_at=completed_at,
                )

            subject = self._person_subject(request.question)
            if not subject and "project" in request.question.lower():
                about = re.search(
                    r"(?i)(?:about|project)\s+([A-Za-z0-9][\w .'-]{1,60})\??\s*$",
                    request.question.strip(),
                )
                if about:
                    subject = about.group(1).strip()
            if subject and subject.lower() not in {
                "project",
                "is",
                "my",
                "current",
                "the",
            }:
                mention_evidence = self._memory_mentions_subject(snapshot, subject)
                if not mention_evidence and not memory_projects:
                    return self._build_result(
                        request=request,
                        status="needs_information",
                        conclusion=f"I don't have information about {subject}.",
                        confidence=self.needs_info_confidence,
                        assumptions=[],
                        evidence=[],
                        uncertainties=["No grounded project evidence in context"],
                        contradictions=contradictions,
                        missing_information=[subject],
                        decision_factors=["Do not invent project facts"],
                        completed_at=completed_at,
                    )
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion="No current project is available in the supplied context.",
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=[],
                uncertainties=["Project information is absent"],
                contradictions=contradictions,
                missing_information=missing,
                decision_factors=[],
                completed_at=completed_at,
            )

        if focus == "task":
            if situation.active_task is not None:
                evidence.extend(self._situation_evidence(situation))
                return self._build_result(
                    request=request,
                    status="completed",
                    conclusion=f"The current task is {situation.active_task.name}.",
                    confidence=self.completed_confidence,
                    assumptions=["Current situation active_task is authoritative"],
                    evidence=evidence,
                    uncertainties=[],
                    contradictions=contradictions,
                    missing_information=[],
                    decision_factors=["Prefer current_situation.active_task"],
                    completed_at=completed_at,
                )
            missing.append("An active or current task in context")
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion="No current task is available in the supplied context.",
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=[],
                uncertainties=["Task information is absent"],
                contradictions=contradictions,
                missing_information=missing,
                decision_factors=[],
                completed_at=completed_at,
            )

        if focus == "goal":
            if situation.active_goal is not None:
                evidence.extend(self._situation_evidence(situation))
                return self._build_result(
                    request=request,
                    status="completed",
                    conclusion=f"The current goal is {situation.active_goal.name}.",
                    confidence=self.completed_confidence,
                    assumptions=["Current situation active_goal is authoritative"],
                    evidence=evidence,
                    uncertainties=[],
                    contradictions=contradictions,
                    missing_information=[],
                    decision_factors=["Prefer current_situation.active_goal"],
                    completed_at=completed_at,
                )
            if len(snapshot.active_goals) == 1:
                goal = snapshot.active_goals[0]
                return self._build_result(
                    request=request,
                    status="completed",
                    conclusion=f"The current goal is {goal.name}.",
                    confidence=0.7,
                    assumptions=["Using sole active goal"],
                    evidence=[self._entity_evidence(goal)],
                    uncertainties=[
                        "No explicit current_situation.active_goal override"
                    ],
                    contradictions=contradictions,
                    missing_information=[],
                    decision_factors=["Single active goal available"],
                    completed_at=completed_at,
                )
            user_goals = list(getattr(snapshot, "user_goals", []) or [])
            if len(user_goals) == 1:
                goal = user_goals[0]
                return self._build_result(
                    request=request,
                    status="completed",
                    conclusion=(
                        f"The current structured goal is {goal.name} "
                        f"(priority {goal.priority})."
                    ),
                    confidence=0.75,
                    assumptions=["Using sole relevant structured user goal"],
                    evidence=[
                        ReasoningEvidence(
                            source_type="goal",
                            source_id=goal.goal_id,
                            field="name",
                            fact=goal.name,
                        )
                    ],
                    uncertainties=[],
                    contradictions=contradictions,
                    missing_information=[],
                    decision_factors=["user_goals from Goals layer"],
                    completed_at=completed_at,
                )
            if user_goals:
                ranked = ", ".join(
                    f"{goal.name} (priority {goal.priority})" for goal in user_goals
                )
                return self._build_result(
                    request=request,
                    status="completed",
                    conclusion=f"Active structured goals by priority: {ranked}.",
                    confidence=0.8,
                    assumptions=[],
                    evidence=[
                        ReasoningEvidence(
                            source_type="goal",
                            source_id=goal.goal_id,
                            field="priority",
                            fact=str(goal.priority),
                        )
                        for goal in user_goals
                    ],
                    uncertainties=[],
                    contradictions=contradictions,
                    missing_information=[],
                    decision_factors=["Ordered by explicit priority"],
                    completed_at=completed_at,
                )
            missing.append("An active or current goal in context")
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion="No current goal is available in the supplied context.",
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=[],
                uncertainties=["Goal information is absent"],
                contradictions=contradictions,
                missing_information=missing,
                decision_factors=[],
                completed_at=completed_at,
            )

        if focus == "priority":
            user_goals = list(getattr(snapshot, "user_goals", []) or [])
            if not user_goals:
                return self._build_result(
                    request=request,
                    status="needs_information",
                    conclusion="No structured goals are available to rank by priority.",
                    confidence=self.needs_info_confidence,
                    assumptions=[],
                    evidence=[],
                    uncertainties=["Priority ranking requires structured goals"],
                    contradictions=contradictions,
                    missing_information=["Active structured goals with priorities"],
                    decision_factors=[],
                    completed_at=completed_at,
                )
            top = user_goals[0]
            return self._build_result(
                request=request,
                status="completed",
                conclusion=(
                    f"Highest-priority active goal is {top.name} "
                    f"with priority {top.priority}."
                ),
                confidence=0.85,
                assumptions=["Priority values are explicit structured fields"],
                evidence=[
                    ReasoningEvidence(
                        source_type="goal",
                        source_id=top.goal_id,
                        field="priority",
                        fact=str(top.priority),
                    )
                ],
                uncertainties=[],
                contradictions=contradictions,
                missing_information=[],
                decision_factors=["Explicit goal.priority ordering"],
                completed_at=completed_at,
            )

        if focus == "value":
            values = list(getattr(snapshot, "important_values", []) or [])
            if not values:
                return self._build_result(
                    request=request,
                    status="needs_information",
                    conclusion="No important values are recorded in the supplied context.",
                    confidence=self.needs_info_confidence,
                    assumptions=[],
                    evidence=[],
                    uncertainties=["Value information is absent"],
                    contradictions=contradictions,
                    missing_information=["Important values"],
                    decision_factors=[],
                    completed_at=completed_at,
                )
            names = ", ".join(
                f"{value.name} (importance {value.importance})" for value in values
            )
            return self._build_result(
                request=request,
                status="completed",
                conclusion=f"Important values: {names}.",
                confidence=0.8,
                assumptions=[],
                evidence=[
                    ReasoningEvidence(
                        source_type="value",
                        source_id=value.value_id,
                        field="importance",
                        fact=str(value.importance),
                    )
                    for value in values
                ],
                uncertainties=[],
                contradictions=contradictions,
                missing_information=[],
                decision_factors=["Explicit value.importance"],
                completed_at=completed_at,
            )

        if focus == "motivation":
            goal_id = request.constraints.get("goal_id")
            motivations = list(getattr(snapshot, "relevant_motivations", []) or [])
            if goal_id:
                matched = [
                    item
                    for item in motivations
                    if True
                ]
                if not matched:
                    return self._build_result(
                        request=request,
                        status="needs_information",
                        conclusion="No motivation is currently recorded.",
                        confidence=self.needs_info_confidence,
                        assumptions=[],
                        evidence=[],
                        uncertainties=[],
                        contradictions=contradictions,
                        missing_information=["Explicit motivation linked to the goal"],
                        decision_factors=[
                            "Do not invent motivations or psychological causes"
                        ],
                        completed_at=completed_at,
                    )
            if not motivations:
                return self._build_result(
                    request=request,
                    status="needs_information",
                    conclusion="No motivation is currently recorded.",
                    confidence=self.needs_info_confidence,
                    assumptions=[],
                    evidence=[],
                    uncertainties=[],
                    contradictions=contradictions,
                    missing_information=["Explicit motivation records"],
                    decision_factors=[
                        "Do not invent motivations or psychological causes"
                    ],
                    completed_at=completed_at,
                )
            descriptions = "; ".join(item.description for item in motivations)
            return self._build_result(
                request=request,
                status="completed",
                conclusion="Recorded motivations: " + descriptions + ".",
                confidence=0.8,
                assumptions=["Only explicitly linked motivations are reported"],
                evidence=[
                    ReasoningEvidence(
                        source_type="motivation",
                        source_id=item.motivation_id,
                        field="description",
                        fact=item.description,
                    )
                    for item in motivations
                ],
                uncertainties=[],
                contradictions=contradictions,
                missing_information=[],
                decision_factors=["Explicit motivation provenance only"],
                completed_at=completed_at,
            )

        if focus == "preference":
            memories = list(getattr(snapshot, "relevant_memories", None) or [])

            if not memories:
                return self._build_result(
                    request=request,
                    status="needs_information",
                    conclusion="No preference information is currently recorded.",
                    confidence=self.needs_info_confidence,
                    assumptions=[],
                    evidence=[],
                    uncertainties=["No grounded preference memory is available"],
                    contradictions=contradictions,
                    missing_information=["Relevant preference information"],
                    decision_factors=["Do not invent personal preferences"],
                    completed_at=completed_at,
                )

            evidence = []
            facts = []

            for memory in memories:
                content = str(getattr(memory, "content", "") or "").strip()
                memory_id = str(getattr(memory, "memory_id", "") or "memory")

                if not content:
                    continue

                facts.append(content)
                evidence.append(
                    ReasoningEvidence(
                        source_type="memory",
                        source_id=memory_id,
                        field="content",
                        fact=content[:240],
                    )
                )

            if not facts:
                return self._build_result(
                    request=request,
                    status="needs_information",
                    conclusion="No preference information is currently recorded.",
                    confidence=self.needs_info_confidence,
                    assumptions=[],
                    evidence=[],
                    uncertainties=[
                        "Grounded memory contained no usable preference facts"
                    ],
                    contradictions=contradictions,
                    missing_information=["Relevant preference information"],
                    decision_factors=["Do not invent personal preferences"],
                    completed_at=completed_at,
                )

            return self._build_result(
                request=request,
                status="completed",
                conclusion="Recorded preference information: " + "; ".join(facts),
                confidence=0.8,
                assumptions=["Preference is reported from stored memory evidence"],
                evidence=evidence,
                uncertainties=[
                    "Memory evidence represents recorded user statements"
                ],
                contradictions=contradictions,
                missing_information=[],
                decision_factors=["Use grounded memory evidence for preferences"],
                completed_at=completed_at,
            )

        if focus == "focus":
            if situation.current_focus:
                return self._build_result(
                    request=request,
                    status="completed",
                    conclusion=f"The current focus is {situation.current_focus}.",
                    confidence=self.completed_confidence,
                    assumptions=[],
                    evidence=self._situation_evidence(situation),
                    uncertainties=[],
                    contradictions=contradictions,
                    missing_information=[],
                    decision_factors=["current_situation.current_focus"],
                    completed_at=completed_at,
                )
            missing.append("current_situation.current_focus")
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion="No current focus is set in the supplied context.",
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=[],
                uncertainties=["Focus is unknown"],
                contradictions=contradictions,
                missing_information=missing,
                decision_factors=[],
                completed_at=completed_at,
            )

        known_bits: list[str] = []
        if snapshot.identity.get("name"):
            known_bits.append(f"Assistant identity is {snapshot.identity['name']}")
            evidence.append(
                ReasoningEvidence(
                    source_type="identity",
                    source_id=str(snapshot.identity.get("identity_id", "identity")),
                    field="name",
                    fact=str(snapshot.identity["name"]),
                )
            )
        evidence.extend(self._situation_evidence(situation))
        if situation.active_project is not None:
            known_bits.append(f"active project {situation.active_project.name}")
        if situation.active_task is not None:
            known_bits.append(f"active task {situation.active_task.name}")
        if situation.current_focus:
            known_bits.append(f"focus {situation.current_focus}")

        if not known_bits:
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion=(
                    "Insufficient structured context to answer the question "
                    "without speculation."
                ),
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=[],
                uncertainties=["No grounded facts matched the question"],
                contradictions=contradictions,
                missing_information=[
                    "Relevant structured facts answering the question"
                ],
                decision_factors=[],
                completed_at=completed_at,
            )

        return self._build_result(
            request=request,
            status="completed",
            conclusion="Known context: " + "; ".join(known_bits) + ".",
            confidence=0.65,
            assumptions=["Only explicitly present context fields were used"],
            evidence=evidence,
            uncertainties=[
                "Answer is limited to available structured context fields"
            ],
            contradictions=contradictions,
            missing_information=[],
            decision_factors=["Ground answers only in supplied snapshot fields"],
            completed_at=completed_at,
        )

    def _explain(self, request: ReasoningRequest, completed_at: str) -> ReasoningResult:
        snapshot = request.context
        contradictions = self._detect_contradictions(snapshot, request.constraints)
        situation = snapshot.current_situation
        subject = str(request.constraints.get("subject", request.question))
        evidence = self._situation_evidence(situation)

        facts: list[str] = []
        if situation.active_project is not None:
            facts.append(f"active project is {situation.active_project.name}")
        if situation.active_task is not None:
            facts.append(f"active task is {situation.active_task.name}")
        if situation.active_goal is not None:
            facts.append(f"active goal is {situation.active_goal.name}")
        if situation.current_focus:
            facts.append(f"current focus is {situation.current_focus}")
        for preference in snapshot.relevant_preferences:
            facts.append(f"preference: {preference.name}")
            evidence.append(self._entity_evidence(preference))
        for relationship in snapshot.relationships:
            facts.append(
                f"{relationship.source_entity_id} "
                f"{relationship.relationship_type} "
                f"{relationship.target_entity_id}"
            )
            evidence.append(
                ReasoningEvidence(
                    source_type="relationship",
                    source_id=relationship.relationship_id,
                    field="relationship_type",
                    fact=relationship.relationship_type,
                )
            )

        if contradictions:
            return self._build_result(
                request=request,
                status="conflicted",
                conclusion=(
                    f"Cannot reliably explain '{subject}' due to contradictory context."
                ),
                confidence=self.conflicted_confidence,
                assumptions=[],
                evidence=evidence,
                uncertainties=["Contradictions undermine explanation reliability"],
                contradictions=contradictions,
                missing_information=[],
                decision_factors=["Resolve contradictions before explaining"],
                completed_at=completed_at,
            )

        if not facts:
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion=f"No structured context is available to explain '{subject}'.",
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=[],
                uncertainties=["Explanation target lacks supporting context"],
                contradictions=[],
                missing_information=["Supporting world/situation facts"],
                decision_factors=[],
                completed_at=completed_at,
            )

        return self._build_result(
            request=request,
            status="completed",
            conclusion=(
                f"Explanation for '{subject}' based on available context: "
                + "; ".join(facts)
                + "."
            ),
            confidence=0.8,
            assumptions=["Explanation uses only supplied structured facts"],
            evidence=evidence,
            uncertainties=[],
            contradictions=[],
            missing_information=[],
            decision_factors=["Use current situation and related entities"],
            completed_at=completed_at,
        )

    def _summarize(
        self,
        request: ReasoningRequest,
        completed_at: str,
    ) -> ReasoningResult:
        snapshot = request.context
        contradictions = self._detect_contradictions(snapshot, request.constraints)
        parts: list[str] = []
        evidence: list[ReasoningEvidence] = []

        parts.append(
            f"Identity: {snapshot.identity.get('name', 'unknown')} "
            f"({snapshot.identity.get('identity_id', 'unknown')})"
        )
        evidence.append(
            ReasoningEvidence(
                source_type="identity",
                source_id=str(snapshot.identity.get("identity_id", "identity")),
                field="identity_id",
                fact=str(snapshot.identity.get("identity_id", "")),
            )
        )

        situation = snapshot.current_situation
        evidence.extend(self._situation_evidence(situation))
        if situation.current_focus:
            parts.append(f"Focus: {situation.current_focus}")
        if situation.active_project is not None:
            parts.append(f"Active project: {situation.active_project.name}")
        if situation.active_task is not None:
            parts.append(f"Active task: {situation.active_task.name}")
        if situation.active_goal is not None:
            parts.append(f"Active goal: {situation.active_goal.name}")

        if snapshot.active_projects:
            names = ", ".join(entity.name for entity in snapshot.active_projects)
            parts.append(f"Active projects: {names}")
            evidence.extend(
                self._entity_evidence(entity) for entity in snapshot.active_projects
            )
        user_goals = list(getattr(snapshot, "user_goals", []) or [])
        if user_goals:
            names = ", ".join(
                f"{goal.name} (priority {goal.priority})" for goal in user_goals
            )
            parts.append(f"Structured goals: {names}")
            evidence.extend(
                ReasoningEvidence(
                    source_type="goal",
                    source_id=goal.goal_id,
                    field="priority",
                    fact=str(goal.priority),
                )
                for goal in user_goals
            )
        important_values = list(getattr(snapshot, "important_values", []) or [])
        if important_values:
            names = ", ".join(value.name for value in important_values)
            parts.append(f"Important values: {names}")
        if snapshot.recent_events:
            names = ", ".join(entity.name for entity in snapshot.recent_events)
            parts.append(f"Recent events: {names}")
            evidence.extend(
                self._entity_evidence(entity) for entity in snapshot.recent_events
            )
        if snapshot.recent_conversation:
            parts.append(
                f"Recent conversation messages: {len(snapshot.recent_conversation)}"
            )
            last = snapshot.recent_conversation[-1]
            evidence.append(
                ReasoningEvidence(
                    source_type="conversation",
                    source_id=last.message_id,
                    field="content",
                    fact=last.content,
                )
            )

        if contradictions:
            return self._build_result(
                request=request,
                status="conflicted",
                conclusion="Summary blocked by contradictory context: "
                + "; ".join(parts),
                confidence=self.conflicted_confidence,
                assumptions=[],
                evidence=evidence,
                uncertainties=["Contradictions present in summarized context"],
                contradictions=contradictions,
                missing_information=[],
                decision_factors=["Prefer conflict disclosure over silent merge"],
                completed_at=completed_at,
            )

        if len(parts) <= 1 and situation.active_project is None:
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion="Context contains little structured information to summarize.",
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=evidence,
                uncertainties=["Sparse context"],
                contradictions=[],
                missing_information=["Additional world or situation facts"],
                decision_factors=[],
                completed_at=completed_at,
            )

        return self._build_result(
            request=request,
            status="completed",
            conclusion=" | ".join(parts),
            confidence=0.8,
            assumptions=["Summary includes only fields present in ContextSnapshot"],
            evidence=evidence,
            uncertainties=[],
            contradictions=[],
            missing_information=[],
            decision_factors=["Preserve explicit identity/situation/world facts"],
            completed_at=completed_at,
        )

    def _compare(self, request: ReasoningRequest, completed_at: str) -> ReasoningResult:
        items = request.constraints.get("items")
        if not isinstance(items, list) or len(items) < 2:
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion="Compare mode requires constraints.items with at least two items.",
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=[],
                uncertainties=[],
                contradictions=[],
                missing_information=["constraints.items with >= 2 entries"],
                decision_factors=[],
                completed_at=completed_at,
            )

        normalized: list[dict[str, Any]] = []
        for item in items:
            if isinstance(item, str):
                normalized.append({"id": item, "name": item})
            elif isinstance(item, dict) and "name" in item:
                normalized.append(item)
            else:
                raise ReasoningError(
                    "compare items must be strings or objects with name"
                )

        attribute_keys = [
            key
            for key in sorted(
                {
                    key
                    for item in normalized
                    for key in item.keys()
                    if key not in {"id", "name"}
                }
            )
            if all(key in item for item in normalized)
        ]

        similarities: list[str] = []
        differences: list[str] = []
        missing_attrs: list[str] = []
        evidence: list[ReasoningEvidence] = []

        for index, item in enumerate(normalized):
            evidence.append(
                ReasoningEvidence(
                    source_type="constraint",
                    source_id=str(item.get("id", f"item-{index}")),
                    field="name",
                    fact=str(item["name"]),
                )
            )

        for key in attribute_keys:
            values = [str(item[key]) for item in normalized]
            if len(set(values)) == 1:
                similarities.append(f"{key}={values[0]}")
            else:
                paired = ", ".join(
                    f"{item['name']}={item[key]}" for item in normalized
                )
                differences.append(f"{key}: {paired}")

        all_keys = {
            key
            for item in normalized
            for key in item.keys()
            if key not in {"id", "name"}
        }
        for key in sorted(all_keys):
            if key not in attribute_keys:
                missing_attrs.append(key)

        names = " vs ".join(str(item["name"]) for item in normalized)
        if not attribute_keys:
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion=(
                    f"Cannot compare {names} because no shared comparable attributes "
                    "were supplied."
                ),
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=evidence,
                uncertainties=["No shared attributes available for comparison"],
                contradictions=[],
                missing_information=missing_attrs
                or ["Shared comparable attributes for all items"],
                decision_factors=["Do not invent comparison attributes"],
                completed_at=completed_at,
            )

        conclusion_parts = [f"Comparison of {names}."]
        if similarities:
            conclusion_parts.append("Similarities: " + "; ".join(similarities) + ".")
        if differences:
            conclusion_parts.append("Differences: " + "; ".join(differences) + ".")

        return self._build_result(
            request=request,
            status="completed",
            conclusion=" ".join(conclusion_parts),
            confidence=0.75,
            assumptions=["Only explicitly shared attributes were compared"],
            evidence=evidence,
            uncertainties=[],
            contradictions=[],
            missing_information=missing_attrs,
            decision_factors=attribute_keys,
            completed_at=completed_at,
        )

    def _prioritize_options(
        self,
        options: list[str],
        snapshot: ContextSnapshot,
        constraints: dict[str, Any],
    ) -> list[tuple[str, float, list[str]]]:
        criteria = constraints.get("criteria", [])
        if not isinstance(criteria, list):
            criteria = []
        preferred = constraints.get("prefer")
        scored: list[tuple[str, float, list[str]]] = []

        active_goal_names = {entity.name.lower() for entity in snapshot.active_goals}
        user_goal_names = {
            getattr(goal, "name", "").lower(): int(getattr(goal, "priority", 0))
            for goal in getattr(snapshot, "user_goals", []) or []
        }
        value_names = {
            getattr(value, "name", "").lower()
            for value in getattr(snapshot, "important_values", []) or []
        }
        active_project_names = {
            entity.name.lower() for entity in snapshot.active_projects
        }
        focus = (snapshot.current_situation.current_focus or "").lower()

        for option in options:
            score = 0.0
            factors: list[str] = []
            lowered = option.lower()

            if preferred is not None and str(preferred).lower() == lowered:
                score += 3.0
                factors.append("explicit prefer constraint")
            if any(name and name in lowered for name in active_goal_names):
                score += 2.0
                factors.append("aligns with active goal")
            for name, priority in user_goal_names.items():
                if name and name in lowered:
                    score += 2.0 + (priority / 100.0)
                    factors.append(f"aligns with structured goal priority {priority}")
            if any(name and name in lowered for name in value_names):
                score += 1.5
                factors.append("aligns with important value")
            if any(name and name in lowered for name in active_project_names):
                score += 1.5
                factors.append("aligns with active project")
            if focus and focus in lowered:
                score += 1.0
                factors.append("aligns with current focus")
            if "criteria_match" in criteria and option in constraints.get(
                "criteria_matches", []
            ):
                score += 2.0
                factors.append("matches declared criteria_matches")
            if constraints.get("avoid") and str(constraints["avoid"]).lower() == lowered:
                score -= 5.0
                factors.append("explicit avoid constraint")

            for event in snapshot.recent_events:
                if (
                    event.temporal_class == "upcoming"
                    and event.name.lower() in lowered
                ):
                    score += 1.0
                    factors.append("temporally relevant upcoming event")

            scored.append((option, score, factors))

        scored.sort(key=lambda item: (-item[1], item[0]))
        return scored

    def _decide(self, request: ReasoningRequest, completed_at: str) -> ReasoningResult:
        snapshot = request.context
        contradictions = self._detect_contradictions(snapshot, request.constraints)
        options = request.constraints.get("options")
        if not isinstance(options, list) or not options:
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion="Decide mode requires constraints.options.",
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=[],
                uncertainties=[],
                contradictions=contradictions,
                missing_information=["constraints.options"],
                decision_factors=[],
                completed_at=completed_at,
            )
        if not all(isinstance(option, str) and option.strip() for option in options):
            raise ReasoningError("decide options must be non-empty strings")

        if contradictions:
            return self._build_result(
                request=request,
                status="conflicted",
                conclusion="Decision blocked due to contradictory context.",
                confidence=self.conflicted_confidence,
                assumptions=[],
                evidence=self._situation_evidence(snapshot.current_situation),
                uncertainties=["Contradictions prevent a justified decision"],
                contradictions=contradictions,
                missing_information=[],
                decision_factors=["Resolve contradictions before deciding"],
                completed_at=completed_at,
            )

        ranked = self._prioritize_options(options, snapshot, request.constraints)
        best_option, best_score, best_factors = ranked[0]
        second_score = ranked[1][1] if len(ranked) > 1 else None

        evidence = self._situation_evidence(snapshot.current_situation)
        for goal in snapshot.active_goals:
            evidence.append(self._entity_evidence(goal))

        if best_score <= 0:
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion=(
                    "No option is sufficiently supported by available goals, "
                    "constraints, or situation context."
                ),
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=evidence,
                uncertainties=["Insufficient decision support in context"],
                contradictions=[],
                missing_information=[
                    "Clear criteria or context linking options to goals/constraints"
                ],
                decision_factors=[factor for _, _, factors in ranked for factor in factors],
                completed_at=completed_at,
            )

        if second_score is not None and best_score == second_score:
            return self._build_result(
                request=request,
                status="needs_information",
                conclusion=(
                    "Top options are tied under current criteria; additional "
                    "information is required to decide."
                ),
                confidence=self.needs_info_confidence,
                assumptions=[],
                evidence=evidence,
                uncertainties=["Tied top options"],
                contradictions=[],
                missing_information=["Tie-breaking criterion"],
                decision_factors=best_factors,
                completed_at=completed_at,
            )

        return self._build_result(
            request=request,
            status="completed",
            conclusion=f"Selected option: {best_option}.",
            confidence=min(0.9, 0.55 + best_score * 0.1),
            assumptions=[
                "Priority used only explicit constraints and structured context"
            ],
            evidence=evidence,
            uncertainties=[],
            contradictions=[],
            missing_information=[],
            decision_factors=best_factors
            or ["Highest deterministic priority score"],
            completed_at=completed_at,
        )

    def _identify_missing(
        self,
        request: ReasoningRequest,
        completed_at: str,
    ) -> ReasoningResult:
        snapshot = request.context
        focus = self._question_focus(request.question)
        known: list[str] = []
        missing: list[str] = []
        evidence: list[ReasoningEvidence] = []
        situation = snapshot.current_situation

        if snapshot.identity.get("name"):
            known.append(f"identity.name={snapshot.identity['name']}")
            evidence.append(
                ReasoningEvidence(
                    source_type="identity",
                    source_id=str(snapshot.identity.get("identity_id", "identity")),
                    field="name",
                    fact=str(snapshot.identity["name"]),
                )
            )

        def note_entity(label: str, entity: Any | None, missing_label: str) -> None:
            if entity is not None:
                known.append(f"{label}={entity.name}")
                evidence.append(self._entity_evidence(entity))
            else:
                missing.append(missing_label)

        if focus in {"project", "general", "focus"}:
            note_entity(
                "active_project",
                situation.active_project,
                "current/active project selection",
            )
        if focus in {"task", "general"}:
            note_entity(
                "active_task",
                situation.active_task,
                "current/active task selection",
            )
        if focus in {"goal", "general"}:
            note_entity(
                "active_goal",
                situation.active_goal,
                "current/active goal selection",
            )
        if focus == "focus" or focus == "general":
            if situation.current_focus:
                known.append(f"current_focus={situation.current_focus}")
            else:
                missing.append("current focus")

        required = request.constraints.get("required_fields")
        if isinstance(required, list):
            for field_name in required:
                if not isinstance(field_name, str):
                    continue
                if field_name == "active_project" and situation.active_project is None:
                    missing.append("active_project")
                elif field_name == "active_task" and situation.active_task is None:
                    missing.append("active_task")
                elif field_name == "active_goal" and situation.active_goal is None:
                    missing.append("active_goal")
                elif field_name == "options" and not request.constraints.get("options"):
                    missing.append("decision options")
                elif field_name == "deadline" and "deadline" not in request.constraints:
                    missing.append("deadline")

        dedup_missing: list[str] = []
        for item in missing:
            if item not in dedup_missing:
                dedup_missing.append(item)

        why = [
            f"'{item}' is required to answer '{request.question}' without speculation"
            for item in dedup_missing
        ]

        if not dedup_missing:
            return self._build_result(
                request=request,
                status="completed",
                conclusion=(
                    "No critical information appears missing for this question. "
                    "Known: "
                    + ("; ".join(known) if known else "none")
                    + "."
                ),
                confidence=0.7,
                assumptions=[],
                evidence=evidence,
                uncertainties=[],
                contradictions=[],
                missing_information=[],
                decision_factors=why,
                completed_at=completed_at,
            )

        return self._build_result(
            request=request,
            status="needs_information",
            conclusion=(
                "Missing information identified. Known: "
                + ("; ".join(known) if known else "none")
                + ". Missing: "
                + "; ".join(dedup_missing)
                + "."
            ),
            confidence=self.needs_info_confidence,
            assumptions=[],
            evidence=evidence,
            uncertainties=["Answer would require unsupported speculation"],
            contradictions=[],
            missing_information=dedup_missing,
            decision_factors=why,
            completed_at=completed_at,
        )
