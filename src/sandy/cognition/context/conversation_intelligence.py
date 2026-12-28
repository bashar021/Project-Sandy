"""Stage 6 — Lightweight conversational intelligence (deterministic, bounded).

Conversation-scoped state only. Not Memory, not Knowledge, not Security.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from src.sandy.infrastructure.persistence.state import SandyState

CONVERSATION_INTENTS = frozenset(
    {
        "question",
        "follow_up",
        "clarification",
        "correction",
        "request",
        "explanation",
        "summary",
        "comparison",
        "decision",
        "planning",
        "continuation",
        "topic_change",
        "confirmation",
        "explicit_instruction",
        "other",
    }
)

TOPIC_RELATIONS = frozenset({"same", "related", "new", "return"})
REFERENCE_STATUSES = frozenset({"none", "resolved", "ambiguous"})
CONVERSATION_PHASES = frozenset(
    {
        "opening",
        "question",
        "follow_up",
        "clarification",
        "decision",
        "implementation",
        "correction",
        "topic_switch",
    }
)

_TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)
_STOP = frozenset(
    {
        "a",
        "an",
        "the",
        "is",
        "are",
        "was",
        "were",
        "be",
        "to",
        "of",
        "in",
        "for",
        "on",
        "with",
        "at",
        "by",
        "from",
        "and",
        "or",
        "but",
        "if",
        "then",
        "so",
        "not",
        "no",
        "do",
        "does",
        "did",
        "can",
        "could",
        "should",
        "would",
        "will",
        "i",
        "me",
        "my",
        "we",
        "our",
        "you",
        "your",
        "it",
        "this",
        "that",
        "these",
        "those",
        "they",
        "them",
        "their",
        "what",
        "which",
        "who",
        "how",
        "when",
        "where",
        "why",
        "please",
        "about",
        "into",
        "just",
        "also",
        "very",
        "let",
        "lets",
        "let's",
    }
)

_REFERENCE_MARKERS = (
    "it",
    "this",
    "that",
    "they",
    "them",
    "those",
    "these",
    "the previous one",
    "the second option",
    "that project",
    "continue",
    "go ahead",
    "what you said earlier",
    "earlier",
    "previous",
)

_TOPIC_CHANGE_MARKERS = (
    "let's talk about",
    "lets talk about",
    "switching to",
    "switch to",
    "now about",
    "instead let's",
    "new topic",
    "change topic",
    "talking about",
)

_CORRECTION_MARKERS = (
    "no,",
    "no ",
    "actually,",
    "actually ",
    "not ",
    "we moved to",
    "we use",
    "it's not",
    "it is not",
    "correction:",
    "wrong,",
)

_EXPLICIT_REMEMBER = re.compile(
    r"\bremember\b.+\b(i prefer|that i|my preference|i like)\b",
    re.IGNORECASE,
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _tokens(text: str) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in _TOKEN_RE.findall((text or "").lower()):
        if raw in _STOP or len(raw) < 2:
            continue
        if raw not in seen:
            seen.add(raw)
            out.append(raw)
    return out


def _clip(text: str | None, limit: int) -> str | None:
    if text is None:
        return None
    value = " ".join(str(text).split())
    if not value:
        return None
    if len(value) <= limit:
        return value
    return value[: max(0, limit - 12)].rstrip() + " [truncated]"


@dataclass(frozen=True)
class ConversationalState:
    """Bounded conversation-scoped intelligence state (not durable memory)."""

    conversation_id: str
    current_topic: str | None = None
    previous_topics: tuple[str, ...] = ()
    active_subject: str | None = None
    conversation_intent: str = "other"
    topic_relation: str = "new"
    current_question: str | None = None
    pending_clarification: str | None = None
    reference_status: str = "none"
    resolved_reference: str | None = None
    conversation_phase: str = "opening"
    relevant_references: tuple[str, ...] = ()
    last_correction: str | None = None
    pending_memory_proposal: dict[str, Any] | None = None
    pending_controlled_action: dict[str, Any] | None = None
    updated_at: str = field(default_factory=_now)
    turn_count: int = 0

    def __post_init__(self) -> None:
        if not self.conversation_id or not str(self.conversation_id).strip():
            raise ValueError("conversation_id is required")
        if self.conversation_intent not in CONVERSATION_INTENTS:
            raise ValueError(f"invalid conversation_intent: {self.conversation_intent}")
        if self.topic_relation not in TOPIC_RELATIONS:
            raise ValueError(f"invalid topic_relation: {self.topic_relation}")
        if self.reference_status not in REFERENCE_STATUSES:
            raise ValueError(f"invalid reference_status: {self.reference_status}")
        if self.conversation_phase not in CONVERSATION_PHASES:
            raise ValueError(f"invalid conversation_phase: {self.conversation_phase}")
        # Bound collections.
        prev = tuple(t for t in self.previous_topics if t)[:5]
        refs = tuple(r for r in self.relevant_references if r)[:5]
        object.__setattr__(self, "previous_topics", prev)
        object.__setattr__(self, "relevant_references", refs)
        object.__setattr__(
            self, "current_topic", _clip(self.current_topic, 120)
        )
        object.__setattr__(
            self, "active_subject", _clip(self.active_subject, 120)
        )
        object.__setattr__(
            self, "current_question", _clip(self.current_question, 240)
        )
        object.__setattr__(
            self, "pending_clarification", _clip(self.pending_clarification, 240)
        )
        object.__setattr__(
            self, "resolved_reference", _clip(self.resolved_reference, 120)
        )
        object.__setattr__(
            self, "last_correction", _clip(self.last_correction, 240)
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ConversationalState:
        return cls(
            conversation_id=str(data["conversation_id"]),
            current_topic=data.get("current_topic"),
            previous_topics=tuple(data.get("previous_topics") or ()),
            active_subject=data.get("active_subject"),
            conversation_intent=str(data.get("conversation_intent") or "other"),
            topic_relation=str(data.get("topic_relation") or "new"),
            current_question=data.get("current_question"),
            pending_clarification=data.get("pending_clarification"),
            reference_status=str(data.get("reference_status") or "none"),
            resolved_reference=data.get("resolved_reference"),
            conversation_phase=str(data.get("conversation_phase") or "opening"),
            relevant_references=tuple(data.get("relevant_references") or ()),
            last_correction=data.get("last_correction"),
            pending_memory_proposal=data.get("pending_memory_proposal"),
            pending_controlled_action=data.get("pending_controlled_action"),
            updated_at=str(data.get("updated_at") or _now()),
            turn_count=int(data.get("turn_count") or 0),
        )


class ConversationalStateStore:
    """Persists conversation-scoped intelligence state."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS conversation_thread_state (
                conversation_id TEXT PRIMARY KEY,
                state_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )

    def get(self, conversation_id: str) -> ConversationalState | None:
        row = self.state.fetch_one(
            """
            SELECT state_json FROM conversation_thread_state
            WHERE conversation_id = ?
            """,
            (conversation_id,),
        )
        if row is None:
            return None
        data = json.loads(row[0])
        return ConversationalState.from_dict(data)

    def save(self, state: ConversationalState) -> ConversationalState:
        payload = json.dumps(state.to_dict(), sort_keys=True)
        self.state.execute(
            """
            INSERT INTO conversation_thread_state (
                conversation_id, state_json, updated_at
            ) VALUES (?, ?, ?)
            ON CONFLICT(conversation_id) DO UPDATE SET
                state_json=excluded.state_json,
                updated_at=excluded.updated_at
            """,
            (state.conversation_id, payload, state.updated_at),
        )
        return state


def extract_topic(text: str) -> str | None:
    lowered = (text or "").strip().lower()
    for marker in _TOPIC_CHANGE_MARKERS:
        if marker in lowered:
            after = lowered.split(marker, 1)[1].strip(" .?!:,")
            tokens = _tokens(after)[:6]
            if tokens:
                return " ".join(tokens)
    # Noun-ish content tokens.
    tokens = _tokens(text)[:6]
    if not tokens:
        return None
    return " ".join(tokens)


def classify_intent(text: str, *, prior: ConversationalState | None) -> str:
    lowered = (text or "").strip().lower()
    if not lowered:
        return "other"
    if _EXPLICIT_REMEMBER.search(lowered):
        return "explicit_instruction"
    if any(lowered.startswith(m) or f" {m}" in f" {lowered}" for m in _CORRECTION_MARKERS):
        # Prefer correction when negation/correction markers appear early.
        if lowered.startswith("no") or "actually" in lowered[:24] or "moved to" in lowered:
            return "correction"
    if any(m in lowered for m in _TOPIC_CHANGE_MARKERS):
        return "topic_change"
    if prior and prior.pending_clarification and len(_tokens(text)) <= 8:
        return "clarification"
    if any(m in lowered for m in ("continue", "go ahead", "carry on")):
        return "continuation"
    # Ambiguous/reference-heavy questions are follow-ups, not new decisions.
    if _has_reference_marker(lowered) or "which one" in lowered or "which of" in lowered:
        if prior is not None and prior.current_topic:
            return "follow_up"
    if any(
        m in lowered
        for m in ("compare", "versus", " vs ", "difference between")
    ):
        return "comparison"
    if any(m in lowered for m in ("summarize", "summary", "tldr")):
        return "summary"
    # Short continuation questions about an existing topic.
    if prior is not None and prior.current_topic and lowered.endswith("?"):
        if len(_tokens(text)) <= 12:
            return "follow_up"
    if any(m in lowered for m in ("decide", "should i choose", "which option")):
        return "decision"
    if any(m in lowered for m in ("plan", "roadmap", "next steps")):
        return "planning"
    if any(m in lowered for m in ("explain", "why", "how does")):
        return "explanation"
    if _has_reference_marker(lowered) and (
        prior is not None and prior.current_topic
    ):
        return "follow_up"
    if lowered.endswith("?") or lowered.startswith(
        ("what", "why", "how", "when", "where", "which", "who")
    ):
        return "question"
    if any(m in lowered for m in ("please", "can you", "could you")):
        return "request"
    if prior is not None and prior.current_topic and len(_tokens(text)) <= 10:
        return "follow_up"
    return "other"


def _has_reference_marker(lowered: str) -> bool:
    return any(m in lowered for m in _REFERENCE_MARKERS)


def _topic_relation(
    prior_topic: str | None,
    new_topic: str | None,
    previous_topics: tuple[str, ...],
    intent: str,
) -> str:
    if intent == "topic_change":
        if new_topic and any(
            _token_overlap(new_topic, old) >= 0.6 for old in previous_topics
        ):
            return "return"
        return "new"
    if not prior_topic or not new_topic:
        return "new" if not prior_topic else "same"
    overlap = _token_overlap(prior_topic, new_topic)
    if overlap >= 0.5:
        return "same"
    if overlap >= 0.25:
        return "related"
    if any(_token_overlap(new_topic, old) >= 0.6 for old in previous_topics):
        return "return"
    if intent in {"follow_up", "continuation", "clarification", "correction"}:
        return "same"
    return "new"


def _token_overlap(a: str, b: str) -> float:
    ta, tb = set(_tokens(a)), set(_tokens(b))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / float(len(ta | tb))


def _resolve_reference(
    text: str,
    *,
    prior: ConversationalState | None,
    recent_texts: list[str],
) -> tuple[str, str | None, tuple[str, ...]]:
    lowered = (text or "").lower()
    if not (
        _has_reference_marker(lowered)
        or "which one" in lowered
        or "which of" in lowered
    ):
        return "none", None, ()

    candidates: list[str] = []
    if prior and prior.active_subject:
        candidates.append(prior.active_subject)
    if prior and prior.current_topic:
        candidates.append(prior.current_topic)
    for blob in recent_texts[-6:]:
        topic = extract_topic(blob)
        if topic and topic not in candidates:
            candidates.append(topic)

    # Deduplicate while preserving order.
    uniq: list[str] = []
    seen: set[str] = set()
    for c in candidates:
        key = c.casefold()
        if key in seen:
            continue
        seen.add(key)
        uniq.append(c)
    uniq = uniq[:5]

    if len(uniq) == 0:
        return "ambiguous", None, ()
    if len(uniq) == 1:
        return "resolved", uniq[0], tuple(uniq)
    # Multiple distinct topics/subjects with a vague reference → clarify.
    # Exception: explicit "that project" / "continue" with a clear current topic.
    if prior and prior.current_topic and any(
        m in lowered for m in ("continue", "go ahead", "that project")
    ):
        return "resolved", prior.current_topic, tuple(uniq)
    if prior and prior.active_subject and "the previous one" in lowered:
        return "resolved", prior.active_subject, tuple(uniq)
    return "ambiguous", None, tuple(uniq)


def analyze_turn(
    *,
    conversation_id: str,
    user_text: str,
    prior: ConversationalState | None,
    recent_user_texts: list[str] | None = None,
    missing_information: list[str] | None = None,
) -> ConversationalState:
    """Deterministically update conversational state for one user turn."""
    intent = classify_intent(user_text, prior=prior)
    extracted = extract_topic(user_text)
    prior_topic = prior.current_topic if prior else None
    previous = list(prior.previous_topics) if prior else []
    if prior_topic and intent == "topic_change" and extracted:
        if prior_topic not in previous:
            previous.insert(0, prior_topic)

    relation = _topic_relation(
        prior_topic,
        extracted or prior_topic,
        tuple(previous),
        intent,
    )

    if relation == "return" and extracted:
        # Restore returned topic as current; keep others.
        current_topic = extracted
    elif intent in {"follow_up", "continuation", "clarification", "correction"}:
        current_topic = prior_topic or extracted
    elif relation == "same":
        current_topic = prior_topic or extracted
    else:
        current_topic = extracted or prior_topic

    ref_status, resolved, refs = _resolve_reference(
        user_text,
        prior=prior,
        recent_texts=list(recent_user_texts or []),
    )

    pending = None
    if ref_status == "ambiguous":
        pending = "Which item are you referring to?"
    elif missing_information:
        pending = _clip(
            "Need clarification: " + "; ".join(str(x) for x in missing_information[:3]),
            240,
        )
    elif intent == "clarification":
        pending = None  # user answered
    elif prior and prior.pending_clarification and intent not in {
        "clarification",
        "correction",
        "topic_change",
    }:
        # Keep pending only if still unanswered and still ambiguous/follow-up.
        if ref_status == "ambiguous":
            pending = prior.pending_clarification

    phase = {
        "topic_change": "topic_switch",
        "correction": "correction",
        "clarification": "clarification",
        "decision": "decision",
        "planning": "implementation",
        "follow_up": "follow_up",
        "continuation": "follow_up",
        "question": "question",
    }.get(intent, "follow_up" if prior and prior.turn_count else "opening")

    last_correction = prior.last_correction if prior else None
    if intent == "correction":
        last_correction = _clip(user_text, 240)

    active_subject = resolved or (
        prior.active_subject if prior and intent in {"follow_up", "continuation"} else None
    )
    if intent == "correction" and extracted:
        active_subject = extracted

    question = None
    if intent in {"question", "follow_up", "decision", "planning"}:
        question = _clip(user_text, 240)

    return ConversationalState(
        conversation_id=conversation_id,
        current_topic=current_topic,
        previous_topics=tuple(previous[:5]),
        active_subject=active_subject,
        conversation_intent=intent,
        topic_relation=relation,
        current_question=question,
        pending_clarification=pending,
        reference_status=ref_status,
        resolved_reference=resolved,
        conversation_phase=phase,
        relevant_references=refs,
        last_correction=last_correction,
        pending_memory_proposal=(
            prior.pending_memory_proposal if prior else None
        ),
        pending_controlled_action=(
            prior.pending_controlled_action if prior else None
        ),
        updated_at=_now(),
        turn_count=(prior.turn_count if prior else 0) + 1,
    )


class ConversationIntelligenceService:
    """Owns conversation-scoped intelligence state updates (read/write state only)."""

    def __init__(self, state: SandyState) -> None:
        self.store = ConversationalStateStore(state)

    def initialize(self) -> None:
        self.store.initialize()

    def get_state(self, conversation_id: str) -> ConversationalState | None:
        return self.store.get(conversation_id)

    def analyze(
        self,
        *,
        conversation_id: str,
        user_text: str,
        recent_user_texts: list[str] | None = None,
        missing_information: list[str] | None = None,
    ) -> ConversationalState:
        """
        Analyze one user turn into a candidate conversational state.

        Does not persist. Callers must save explicitly after a successful
        intelligence/model turn.
        """
        prior = self.store.get(conversation_id)
        return analyze_turn(
            conversation_id=conversation_id,
            user_text=user_text,
            prior=prior,
            recent_user_texts=recent_user_texts,
            missing_information=missing_information,
        )

    def save(self, state: ConversationalState) -> ConversationalState:
        """Persist a previously analyzed conversational-state candidate."""
        return self.store.save(state)

    def analyze_and_save(
        self,
        *,
        conversation_id: str,
        user_text: str,
        recent_user_texts: list[str] | None = None,
        missing_information: list[str] | None = None,
    ) -> ConversationalState:
        """Compatibility helper: analyze then immediately persist."""
        return self.save(
            self.analyze(
                conversation_id=conversation_id,
                user_text=user_text,
                recent_user_texts=recent_user_texts,
                missing_information=missing_information,
            )
        )
