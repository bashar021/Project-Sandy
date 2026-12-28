"""Stage 4 — Memory & Knowledge grounding (read-only selection).

Grounding asks existing MemoryStore / KnowledgeStore authorities for candidates,
then selects, ranks, dedupes, and bounds items for one intelligence request.

It does not own memory or knowledge lifecycle, does not write, and does not
authorize actions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol

from src.sandy.cognition.memory.memory import tokenize

if TYPE_CHECKING:
    from src.sandy.cognition.knowledge.knowledge import Knowledge, KnowledgeStore
    from src.sandy.cognition.memory.memory import MemoryMatch, MemoryStore


class GroundingError(ValueError):
    """Invalid grounding request or unusable grounding input."""


@dataclass(frozen=True)
class GroundingRequest:
    """Immutable grounding query derived from an intelligence request."""

    request_id: str
    conversation_id: str
    query: str
    subject: str | None = None
    project_id: str | None = None
    entity_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.request_id, str) or not self.request_id.strip():
            raise GroundingError("request_id is required")
        if not isinstance(self.conversation_id, str) or not self.conversation_id.strip():
            raise GroundingError("conversation_id is required")
        if not isinstance(self.query, str):
            raise GroundingError("query must be a string")
        object.__setattr__(self, "request_id", self.request_id.strip())
        object.__setattr__(self, "conversation_id", self.conversation_id.strip())
        object.__setattr__(self, "query", self.query.strip())
        subject = self.subject.strip() if isinstance(self.subject, str) else None
        object.__setattr__(self, "subject", subject or None)
        project_id = (
            self.project_id.strip() if isinstance(self.project_id, str) else None
        )
        object.__setattr__(self, "project_id", project_id or None)
        normalized: list[str] = []
        seen: set[str] = set()
        for raw in self.entity_ids:
            if not isinstance(raw, str):
                continue
            value = raw.strip()
            if not value or value in seen:
                continue
            seen.add(value)
            normalized.append(value)
        object.__setattr__(self, "entity_ids", tuple(sorted(normalized)))


@dataclass(frozen=True)
class MemoryGroundingItem:
    """Normalized memory fragment for context (no fabricated confidence)."""

    memory_id: str
    content: str
    source: str
    memory_type: str
    created_at: str | None = None
    confidence: float | None = None
    relevance_score: float | None = None
    matched_terms: tuple[str, ...] = ()
    lexical_score: float | None = None
    semantic_score: float | None = None
    retrieval_strategy: str = "lexical"

    def to_dict(self) -> dict[str, Any]:
        return {
            "memory_id": self.memory_id,
            "content": self.content,
            "source": self.source,
            "memory_type": self.memory_type,
            "created_at": self.created_at,
            "confidence": self.confidence,
            "relevance_score": self.relevance_score,
            "matched_terms": list(self.matched_terms),
            "lexical_score": self.lexical_score,
            "semantic_score": self.semantic_score,
            "retrieval_strategy": self.retrieval_strategy,
        }


@dataclass(frozen=True)
class KnowledgeGroundingItem:
    """Normalized knowledge fragment for context (no fabricated confidence)."""

    knowledge_id: str
    subject: str
    content: str
    source: str
    knowledge_type: str
    created_at: str | None = None
    updated_at: str | None = None
    confidence: float | None = None
    relevance_score: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "knowledge_id": self.knowledge_id,
            "subject": self.subject,
            "content": self.content,
            "source": self.source,
            "knowledge_type": self.knowledge_type,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "confidence": self.confidence,
            "relevance_score": self.relevance_score,
        }


@dataclass(frozen=True)
class GroundingResult:
    """Combined optional grounding output for one request."""

    memories: tuple[MemoryGroundingItem, ...] = ()
    knowledge: tuple[KnowledgeGroundingItem, ...] = ()
    sources: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()


class _MemorySearch(Protocol):
    def search_relevant(
        self,
        query: str,
        *,
        limit: int = 5,
        memory_type: str | None = None,
        include_superseded: bool = False,
    ) -> list[Any]: ...


class _KnowledgeRecall(Protocol):
    def recall_all(self) -> list[Any]: ...


_TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)


def _raw_tokens(text: str) -> set[str]:
    return {t.lower() for t in _TOKEN_RE.findall(text or "") if len(t) > 1}

_PREFERENCE_QUERY_ALIASES: dict[str, tuple[str, ...]] = {
    "favorite": ("favorite", "prefer", "like"),
    "prefer": ("favorite", "prefer", "like"),
    "like": ("favorite", "prefer", "like"),
}

def _expand_preference_query(query: str) -> str:
    """Expand narrow preference wording for lexical memory retrieval."""
    tokens = _raw_tokens(query)
    expansions: set[str] = set()

    for token in tokens:
        expansions.update(_PREFERENCE_QUERY_ALIASES.get(token, ()))

    if not expansions:
        return query

    return f"{query} {' '.join(sorted(expansions))}"



def grounding_request_from_intelligence(
    request: Any,
    *,
    subject: str | None = None,
    project_id: str | None = None,
    entity_ids: tuple[str, ...] = (),
) -> GroundingRequest:
    """Build a GroundingRequest from an IntelligenceRequest-like object."""
    return GroundingRequest(
        request_id=str(getattr(request, "request_id", "") or ""),
        conversation_id=str(getattr(request, "conversation_id", "") or ""),
        query=str(getattr(request, "input_text", "") or ""),
        subject=subject,
        project_id=project_id,
        entity_ids=entity_ids,
    )


class MemoryGroundingService:
    """
    Read-only memory grounding.

    Uses hybrid MemoryStore retrieval when available, with lexical fallback.
    Does not create, update, delete, or correct memories.
    """

    def __init__(self, memory_store: MemoryStore | _MemorySearch) -> None:
        if memory_store is None:
            raise TypeError("memory_store is required")
        self._memory = memory_store

    @property
    def memory_store(self) -> MemoryStore | _MemorySearch:
        return self._memory

    def ground(
        self,
        request: GroundingRequest,
        *,
        limit: int = 5,
    ) -> tuple[MemoryGroundingItem, ...]:
        if not isinstance(request, GroundingRequest):
            raise GroundingError("request must be a GroundingRequest")
        if limit <= 0:
            return ()
        if not request.query:
            return ()

        search_query = _expand_preference_query(request.query)
        hybrid = getattr(self._memory, "search_hybrid", None)
        if callable(hybrid):
            matches = hybrid(search_query, limit=limit)
        else:
            matches = self._memory.search_relevant(search_query, limit=limit)
        items: list[MemoryGroundingItem] = []
        seen: set[str] = set()
        for match in matches:
            memory = getattr(match, "memory", None)
            if memory is None:
                continue
            memory_id = str(getattr(memory, "memory_id", "") or "")
            if not memory_id or memory_id in seen:
                continue
            seen.add(memory_id)
            score = getattr(match, "score", None)
            terms = getattr(match, "matched_terms", ()) or ()
            items.append(
                MemoryGroundingItem(
                    memory_id=memory_id,
                    content=str(getattr(memory, "content", "") or ""),
                    source=str(getattr(memory, "source", "memory") or "memory"),
                    memory_type=str(getattr(memory, "memory_type", "") or ""),
                    created_at=getattr(memory, "created_at", None),
                    confidence=getattr(memory, "confidence", None),
                    relevance_score=float(score) if score is not None else None,
                    matched_terms=tuple(str(t) for t in terms),
                    lexical_score=getattr(match, "lexical_score", None),
                    semantic_score=getattr(match, "semantic_score", None),
                    retrieval_strategy=str(
                        getattr(match, "retrieval_strategy", "lexical") or "lexical"
                    ),
                )
            )
            if len(items) >= limit:
                break
        return tuple(items)


class KnowledgeGroundingService:
    """
    Read-only knowledge grounding.

    Uses KnowledgeStore.recall_all plus deterministic lexical/subject ranking.
    Does not create, update, delete, or merge knowledge.
    Knowledge is globally reusable per the existing Knowledge authority
    (no conversation_id column on Knowledge).
    """

    def __init__(self, knowledge_store: KnowledgeStore | _KnowledgeRecall) -> None:
        if knowledge_store is None:
            raise TypeError("knowledge_store is required")
        self._knowledge = knowledge_store

    @property
    def knowledge_store(self) -> KnowledgeStore | _KnowledgeRecall:
        return self._knowledge

    def ground(
        self,
        request: GroundingRequest,
        *,
        limit: int = 5,
    ) -> tuple[KnowledgeGroundingItem, ...]:
        if not isinstance(request, GroundingRequest):
            raise GroundingError("request must be a GroundingRequest")
        if limit <= 0:
            return ()
        if not request.query and not request.subject and not request.entity_ids:
            return ()

        candidates = list(self._knowledge.recall_all())
        scored: list[tuple[float, str, KnowledgeGroundingItem]] = []
        query_tokens = set(tokenize(request.query)) if request.query else set()
        query_raw = _raw_tokens(request.query)
        subject_filter = (request.subject or "").casefold()
        entity_set = {e.casefold() for e in request.entity_ids}
        project = (request.project_id or "").casefold()

        for item in candidates:
            kid = str(getattr(item, "knowledge_id", "") or "")
            if not kid:
                continue
            subject = str(getattr(item, "subject", "") or "")
            content = str(getattr(item, "content", "") or "")
            ktype = str(getattr(item, "knowledge_type", "") or "")
            blob = f"{subject} {content} {ktype}"
            blob_tokens = set(tokenize(blob))
            blob_raw = _raw_tokens(blob)

            score = 0.0
            if subject_filter and subject.casefold() == subject_filter:
                score += 100.0
            if project and project in blob.casefold():
                score += 50.0
            if entity_set:
                hits = sum(1 for e in entity_set if e in blob.casefold())
                if hits:
                    score += 25.0 * hits
            if query_tokens:
                overlap = query_tokens & blob_tokens
                score += float(len(overlap)) * 10.0
                # Prefer denser exact raw-token overlap as a secondary signal.
                score += float(len(query_raw & blob_raw)) * 0.5
            elif request.subject or request.entity_ids:
                # Identifier-driven retrieval without free-text query.
                pass
            else:
                continue

            if score <= 0:
                continue

            scored.append(
                (
                    -score,
                    kid,
                    KnowledgeGroundingItem(
                        knowledge_id=kid,
                        subject=subject,
                        content=content,
                        source="knowledge",
                        knowledge_type=ktype,
                        created_at=getattr(item, "created_at", None),
                        updated_at=getattr(item, "updated_at", None),
                        confidence=None,
                        relevance_score=round(score, 6),
                    ),
                )
            )

        scored.sort()
        out: list[KnowledgeGroundingItem] = []
        seen: set[str] = set()
        for _, kid, grounded in scored:
            if kid in seen:
                continue
            seen.add(kid)
            out.append(grounded)
            if len(out) >= limit:
                break
        return tuple(out)
