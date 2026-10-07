"""Layer #2 — Memory: durable storage and deterministic local relevance retrieval."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState

MEMORY_STATUS_ACTIVE = "active"
MEMORY_STATUS_SUPERSEDED = "superseded"
MEMORY_SOURCE_SYSTEM = "system"
MEMORY_SOURCE_USER = "user"
MEMORY_SOURCE_USER_CORRECTION = "user_correction"
MEMORY_SOURCE_EXPLICIT = "explicit"
MEMORY_SOURCE_LEARNING = "learning"
MEMORY_SENSITIVITY_NORMAL = "normal"
MEMORY_SENSITIVITY_SENSITIVE = "sensitive"
MEMORY_SENSITIVITY_RESTRICTED = "restricted"

_TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)

_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "is",
        "am",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "have",
        "has",
        "had",
        "do",
        "does",
        "did",
        "will",
        "would",
        "could",
        "should",
        "may",
        "might",
        "must",
        "shall",
        "can",
        "need",
        "to",
        "of",
        "in",
        "for",
        "on",
        "with",
        "at",
        "by",
        "from",
        "as",
        "into",
        "about",
        "against",
        "between",
        "through",
        "during",
        "before",
        "after",
        "above",
        "below",
        "what",
        "which",
        "who",
        "whom",
        "this",
        "that",
        "these",
        "those",
        "i",
        "me",
        "my",
        "we",
        "our",
        "you",
        "your",
        "it",
        "its",
        "they",
        "them",
        "their",
        "and",
        "or",
        "but",
        "if",
        "then",
        "than",
        "so",
        "not",
        "no",
        "nor",
        "only",
        "own",
        "same",
        "too",
        "very",
        "just",
        "also",
        "tell",
        "told",
        "how",
        "when",
        "where",
        "why",
    }
)


def _normalize_text(text: str) -> str:
    return " ".join(_TOKEN_RE.findall(text.lower()))


def _stem_token(token: str) -> str:
    if len(token) > 4 and token.endswith("ing"):
        return token[:-3]
    if len(token) > 3 and token.endswith("ed"):
        return token[:-2]
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def tokenize(text: str) -> list[str]:
    """Deterministic token list for relevance scoring."""
    tokens: list[str] = []
    seen: set[str] = set()
    for raw in _TOKEN_RE.findall(text.lower()):
        if raw in _STOPWORDS or len(raw) < 2:
            continue
        stemmed = _stem_token(raw)
        if stemmed in _STOPWORDS or len(stemmed) < 2:
            continue
        if stemmed not in seen:
            seen.add(stemmed)
            tokens.append(stemmed)
    return tokens


@dataclass
class Memory:
    """A single piece of Sandy's persistent memory."""

    memory_id: str
    memory_type: str
    content: str
    created_at: str
    status: str = MEMORY_STATUS_ACTIVE
    source: str = MEMORY_SOURCE_SYSTEM
    updated_at: str | None = None
    superseded_by: str | None = None
    related_knowledge_id: str | None = None
    provenance: str | None = None
    confidence: float | None = None
    sensitivity: str = MEMORY_SENSITIVITY_NORMAL
    inferred: bool = False
    valid_from: str | None = None
    valid_to: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class MemoryMatch:
    """Inspectable relevance result; not persisted."""

    memory: Memory
    score: float
    matched_terms: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, object]:
        return {
            "memory": self.memory.to_dict(),
            "score": self.score,
            "matched_terms": list(self.matched_terms),
        }


@dataclass(frozen=True)
class MemoryExplanation:
    """Safe lifecycle/provenance explanation; never hidden chain-of-thought."""

    memory_id: str
    content: str
    status: str
    source: str
    provenance: str | None
    confidence: float | None
    sensitivity: str
    inferred: bool
    valid_from: str | None
    valid_to: str | None
    superseded_by: str | None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class MemoryStore:
    """Stores and retrieves Sandy's memories."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS memories (
                memory_id TEXT PRIMARY KEY,
                memory_type TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                source TEXT NOT NULL DEFAULT 'system',
                updated_at TEXT,
                superseded_by TEXT,
                related_knowledge_id TEXT,
                provenance TEXT,
                confidence REAL,
                sensitivity TEXT NOT NULL DEFAULT 'normal',
                inferred INTEGER NOT NULL DEFAULT 0,
                valid_from TEXT,
                valid_to TEXT
            )
            """
        )
        self._ensure_columns()

    def _ensure_columns(self) -> None:
        """Additive columns for existing databases (idempotent)."""
        rows = self.state.fetch_all("PRAGMA table_info(memories)")
        existing = {row[1] for row in rows}
        additions = [
            ("status", "TEXT NOT NULL DEFAULT 'active'"),
            ("source", "TEXT NOT NULL DEFAULT 'system'"),
            ("updated_at", "TEXT"),
            ("superseded_by", "TEXT"),
            ("related_knowledge_id", "TEXT"),
            ("provenance", "TEXT"),
            ("confidence", "REAL"),
            ("sensitivity", "TEXT NOT NULL DEFAULT 'normal'"),
            ("inferred", "INTEGER NOT NULL DEFAULT 0"),
            ("valid_from", "TEXT"),
            ("valid_to", "TEXT"),
        ]
        for name, decl in additions:
            if name not in existing:
                self.state.execute(f"ALTER TABLE memories ADD COLUMN {name} {decl}")

    def _generate_memory_id(self) -> str:
        return f"memory-{uuid4().hex}"

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def _row_to_memory(self, row: tuple) -> Memory:
        # Supports both legacy 4-column and extended rows.
        status = row[4] if len(row) > 4 and row[4] else MEMORY_STATUS_ACTIVE
        source = row[5] if len(row) > 5 and row[5] else MEMORY_SOURCE_SYSTEM
        updated_at = row[6] if len(row) > 6 else None
        superseded_by = row[7] if len(row) > 7 else None
        related_knowledge_id = row[8] if len(row) > 8 else None
        provenance = row[9] if len(row) > 9 else None
        confidence = row[10] if len(row) > 10 else None
        sensitivity = row[11] if len(row) > 11 and row[11] else MEMORY_SENSITIVITY_NORMAL
        inferred = bool(row[12]) if len(row) > 12 and row[12] is not None else False
        valid_from = row[13] if len(row) > 13 else None
        valid_to = row[14] if len(row) > 14 else None
        return Memory(
            memory_id=row[0],
            memory_type=row[1],
            content=row[2],
            created_at=row[3],
            status=status,
            source=source,
            updated_at=updated_at,
            superseded_by=superseded_by,
            related_knowledge_id=related_knowledge_id,
            provenance=provenance,
            confidence=confidence,
            sensitivity=sensitivity,
            inferred=inferred,
            valid_from=valid_from,
            valid_to=valid_to,
        )

    _SELECT = """
        SELECT memory_id, memory_type, content, created_at,
               status, source, updated_at, superseded_by, related_knowledge_id,
               provenance, confidence, sensitivity, inferred, valid_from, valid_to
        FROM memories
    """

    def remember(
        self,
        memory_type: str,
        content: str,
        memory_id: str | None = None,
        *,
        source: str = MEMORY_SOURCE_SYSTEM,
        status: str = MEMORY_STATUS_ACTIVE,
        superseded_by: str | None = None,
        related_knowledge_id: str | None = None,
        created_at: str | None = None,
        provenance: str | None = None,
        confidence: float | None = None,
        sensitivity: str = MEMORY_SENSITIVITY_NORMAL,
        inferred: bool = False,
        valid_from: str | None = None,
        valid_to: str | None = None,
    ) -> Memory:
        if memory_id is None:
            memory_id = self._generate_memory_id()

        if not memory_id:
            raise ValueError("Memory ID is required")
        if confidence is not None and not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence must be between 0.0 and 1.0")
        if sensitivity not in {
            MEMORY_SENSITIVITY_NORMAL,
            MEMORY_SENSITIVITY_SENSITIVE,
            MEMORY_SENSITIVITY_RESTRICTED,
        }:
            raise ValueError("unsupported memory sensitivity")

        now = created_at or self._now()
        memory = Memory(
            memory_id=memory_id,
            memory_type=memory_type,
            content=content,
            created_at=now,
            status=status,
            source=source,
            updated_at=now,
            superseded_by=superseded_by,
            related_knowledge_id=related_knowledge_id,
            provenance=provenance,
            confidence=confidence,
            sensitivity=sensitivity,
            inferred=bool(inferred),
            valid_from=valid_from,
            valid_to=valid_to,
        )

        self.state.execute(
            """
            INSERT INTO memories (
                memory_id,
                memory_type,
                content,
                created_at,
                status,
                source,
                updated_at,
                superseded_by,
                related_knowledge_id,
                provenance,
                confidence,
                sensitivity,
                inferred,
                valid_from,
                valid_to
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                memory.memory_id,
                memory.memory_type,
                memory.content,
                memory.created_at,
                memory.status,
                memory.source,
                memory.updated_at,
                memory.superseded_by,
                memory.related_knowledge_id,
                memory.provenance,
                memory.confidence,
                memory.sensitivity,
                int(memory.inferred),
                memory.valid_from,
                memory.valid_to,
            ),
        )

        return memory

    def recall(self, memory_id: str) -> Memory | None:
        row = self.state.fetch_one(
            self._SELECT + " WHERE memory_id = ?",
            (memory_id,),
        )

        if row is None:
            return None

        return self._row_to_memory(row)

    def recall_all(self, *, include_superseded: bool = True) -> list[Memory]:
        if include_superseded:
            rows = self.state.fetch_all(
                self._SELECT + " ORDER BY created_at ASC, memory_id ASC"
            )
        else:
            rows = self.state.fetch_all(
                self._SELECT
                + " WHERE COALESCE(status, 'active') = ? ORDER BY created_at ASC, memory_id ASC",
                (MEMORY_STATUS_ACTIVE,),
            )

        return [self._row_to_memory(row) for row in rows]

    def explain_memory(self, memory_id: str) -> MemoryExplanation | None:
        """Return bounded evidence metadata for one durable memory record."""
        memory = self.recall(memory_id)
        if memory is None:
            return None
        return MemoryExplanation(
            memory_id=memory.memory_id,
            content=memory.content,
            status=memory.status,
            source=memory.source,
            provenance=memory.provenance,
            confidence=memory.confidence,
            sensitivity=memory.sensitivity,
            inferred=memory.inferred,
            valid_from=memory.valid_from,
            valid_to=memory.valid_to,
            superseded_by=memory.superseded_by,
        )

    def forget(self, memory_id: str) -> bool:
        row = self.state.fetch_one(
            """
            SELECT memory_id
            FROM memories
            WHERE memory_id = ?
            """,
            (memory_id,),
        )

        if row is None:
            return False

        self.state.execute(
            """
            DELETE FROM memories
            WHERE memory_id = ?
            """,
            (memory_id,),
        )

        return True

    def update(
        self,
        memory_id: str,
        content: str,
        *,
        source: str | None = None,
        status: str | None = None,
        superseded_by: str | None = None,
        related_knowledge_id: str | None = None,
        updated_at: str | None = None,
        provenance: str | None = None,
        confidence: float | None = None,
        sensitivity: str | None = None,
        inferred: bool | None = None,
        valid_from: str | None = None,
        valid_to: str | None = None,
    ) -> bool:
        existing = self.recall(memory_id)
        if existing is None:
            return False

        now = updated_at or self._now()
        new_source = source if source is not None else existing.source
        new_status = status if status is not None else existing.status
        new_superseded = (
            superseded_by if superseded_by is not None else existing.superseded_by
        )
        new_knowledge = (
            related_knowledge_id
            if related_knowledge_id is not None
            else existing.related_knowledge_id
        )
        new_provenance = provenance if provenance is not None else existing.provenance
        new_confidence = confidence if confidence is not None else existing.confidence
        new_sensitivity = sensitivity if sensitivity is not None else existing.sensitivity
        new_inferred = bool(inferred) if inferred is not None else existing.inferred
        new_valid_from = valid_from if valid_from is not None else existing.valid_from
        new_valid_to = valid_to if valid_to is not None else existing.valid_to
        if new_confidence is not None and not 0.0 <= new_confidence <= 1.0:
            raise ValueError("confidence must be between 0.0 and 1.0")
        if new_sensitivity not in {
            MEMORY_SENSITIVITY_NORMAL,
            MEMORY_SENSITIVITY_SENSITIVE,
            MEMORY_SENSITIVITY_RESTRICTED,
        }:
            raise ValueError("unsupported memory sensitivity")

        self.state.execute(
            """
            UPDATE memories
            SET content = ?,
                source = ?,
                status = ?,
                superseded_by = ?,
                related_knowledge_id = ?,
                provenance = ?,
                confidence = ?,
                sensitivity = ?,
                inferred = ?,
                valid_from = ?,
                valid_to = ?,
                updated_at = ?
            WHERE memory_id = ?
            """,
            (
                content,
                new_source,
                new_status,
                new_superseded,
                new_knowledge,
                new_provenance,
                new_confidence,
                new_sensitivity,
                int(new_inferred),
                new_valid_from,
                new_valid_to,
                now,
                memory_id,
            ),
        )

        return True

    def score_relevance(self, query: str, memory: Memory) -> MemoryMatch:
        """Score one memory against a query (inspectable, deterministic)."""
        query_tokens = tokenize(query)
        if not query_tokens:
            return MemoryMatch(memory=memory, score=0.0, matched_terms=())

        content_norm = _normalize_text(memory.content)
        query_norm = _normalize_text(query)
        memory_tokens = tokenize(memory.content)
        memory_token_set = set(memory_tokens)
        query_token_set = set(query_tokens)

        matched = sorted(query_token_set & memory_token_set)
        if not matched and query_norm and query_norm not in content_norm:
            return MemoryMatch(memory=memory, score=0.0, matched_terms=())

        score = 0.0
        # Exact / partial phrase match.
        if query_norm and query_norm in content_norm:
            score += 10.0
        else:
            # Contiguous bigrams from query present in content.
            for i in range(len(query_tokens) - 1):
                phrase = f"{query_tokens[i]} {query_tokens[i + 1]}"
                if phrase in content_norm:
                    score += 4.0

        overlap = len(matched)
        score += overlap * 2.0
        union = len(query_token_set | memory_token_set)
        if union:
            score += (overlap / union) * 5.0

        # Important multi-character query terms get a small boost when present.
        for term in matched:
            if len(term) >= 5:
                score += 0.5

        return MemoryMatch(
            memory=memory,
            score=round(score, 6),
            matched_terms=tuple(matched),
        )

    def search_relevant(
        self,
        query: str,
        *,
        limit: int = 5,
        memory_type: str | None = None,
        include_superseded: bool = False,
        min_matched_terms: int = 0,
    ) -> list[MemoryMatch]:
        """
        Deterministic local relevance search over durable memories.

        Returns only persisted Memory records ranked by inspectable scores.
        Empty/invalid queries yield an empty list. Ordering is stable for ties.
        """
        if not isinstance(query, str) or not query.strip():
            return []
        if limit <= 0:
            return []
        if min_matched_terms < 0:
            raise ValueError("min_matched_terms must be >= 0")

        query_tokens = tokenize(query)
        if not query_tokens and not _normalize_text(query):
            return []

        candidates = self.recall_all(include_superseded=include_superseded)
        if memory_type is not None:
            candidates = [m for m in candidates if m.memory_type == memory_type]
        if not include_superseded:
            candidates = [
                m
                for m in candidates
                if (m.status or MEMORY_STATUS_ACTIVE) == MEMORY_STATUS_ACTIVE
            ]

        scored: list[MemoryMatch] = []
        for memory in candidates:
            match = self.score_relevance(query, memory)
            if match.score <= 0 or not match.matched_terms:
                continue
            if len(match.matched_terms) < min_matched_terms:
                continue
            scored.append(match)

        # Secondary recency signal among positive matches (bounded, deterministic).
        if scored:
            by_created = sorted(
                scored,
                key=lambda m: (m.memory.created_at, m.memory.memory_id),
            )
            n = len(by_created)
            recency_bonus = {
                item.memory.memory_id: (idx / max(n - 1, 1)) * 0.25
                for idx, item in enumerate(by_created)
            }
            scored = [
                MemoryMatch(
                    memory=item.memory,
                    score=round(item.score + recency_bonus[item.memory.memory_id], 6),
                    matched_terms=item.matched_terms,
                )
                for item in scored
            ]

        scored.sort(key=lambda m: (-m.score, m.memory.memory_id))

        # Deduplicate by memory_id (defensive; recall_all should already be unique).
        seen_ids: set[str] = set()
        unique: list[MemoryMatch] = []
        for item in scored:
            if item.memory.memory_id in seen_ids:
                continue
            seen_ids.add(item.memory.memory_id)
            unique.append(item)
            if len(unique) >= limit:
                break
        return unique
