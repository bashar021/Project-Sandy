"""Layer #2 — Memory: durable storage and deterministic local relevance retrieval."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState

MEMORY_STATUS_ACTIVE = "active"
MEMORY_STATUS_SUPERSEDED = "superseded"
MEMORY_STATUS_INVALIDATED = "invalidated"
MEMORY_STATUS_STALE = "stale"
MEMORY_SOURCE_SYSTEM = "system"
MEMORY_SOURCE_USER = "user"
MEMORY_SOURCE_USER_CORRECTION = "user_correction"
MEMORY_SOURCE_EXPLICIT = "explicit"
MEMORY_SOURCE_LEARNING = "learning"
MEMORY_SOURCE_MEM0_AUTO = "mem0_auto"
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


def _deterministic_fact(text: str) -> str | None:
    """Normalize short, explicit personal facts without an LLM call."""
    value = " ".join(str(text or "").strip().split())
    if not value or value.rstrip().endswith(("?", "？")):
        return None
    value = re.sub(r"(?i)\bfreind\b", "friend", value)
    value = re.sub(
        r"(?i)^(?:ok\s+)?(?:(?:can|could|would)\s+you\s+|please\s+)?"
        r"(?:save|store|remember|record)\s+(?:that\s+)?",
        "",
        value,
    )
    value = re.sub(
        r"(?i)^(?:(?:this|the)\s+)?(?:information|fact)\s+(?:that\s+)?",
        "",
        value,
    ).strip(" .,!;")

    match = re.fullmatch(r"(?i)my\s+name\s+is\s+(.+)", value)
    if match:
        return f"User's name is {match.group(1).strip()}."

    match = re.fullmatch(
        r"(?i)my\s+friend(?:['’]s\s+name|\s+name)?\s+is\s+(.+)", value
    )
    if match:
        return f"{match.group(1).strip()} is user's friend."

    match = re.fullmatch(
        r"(?i)(?:currently\s+)?i\s+am\s+(?:currently\s+)?working\s+on\s+(.+)",
        value,
    )
    if match:
        project = match.group(1).strip()
        if project.lower().startswith("project "):
            project = "Project " + project[8:].strip()
        else:
            project = f"Project {project}"
        return f"My current project is {project}."

    match = re.fullmatch(r"(?i)i\s+am\s+developing\s+(.+)", value)
    if match:
        return f"I am developing {match.group(1).strip()}."

    match = re.fullmatch(
        r"(?i)([A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){0,3})\s+"
        r"(?:work|works|worked)\s+(?:at|on)\s+(.+)",
        value,
    )
    if match:
        return f"{match.group(1).strip()} works at {match.group(2).strip()}."

    match = re.fullmatch(
        r"(?i)([A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){0,3})\s+"
        r"and\s+i\s+(?:both\s+)?work\s+on\s+(.+)",
        value,
    )
    if match:
        return f"{match.group(1).strip()} and I both work on {match.group(2).strip()}."

    if re.fullmatch(r"(?i)project\s+[A-Za-z0-9][^?]{2,160}", value):
        return f"{value.rstrip('.')} .".replace(" .", ".")
    return None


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
    lexical_score: float | None = None
    semantic_score: float | None = None
    retrieval_strategy: str = "lexical"

    def to_dict(self) -> dict[str, object]:
        return {
            "memory": self.memory.to_dict(),
            "score": self.score,
            "matched_terms": list(self.matched_terms),
            "lexical_score": self.lexical_score,
            "semantic_score": self.semantic_score,
            "retrieval_strategy": self.retrieval_strategy,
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


@dataclass(frozen=True)
class MemoryConflict:
    """An explicit unresolved contradiction between two durable records."""

    conflict_id: str
    memory_id_a: str
    memory_id_b: str
    reason: str
    status: str
    resolution: str | None
    created_at: str
    resolved_at: str | None


class MemoryStore:
    """Stores and retrieves Sandy's memories."""

    def __init__(self, state: SandyState, *, semantic_backend: object | None = None) -> None:
        self.state = state
        # Optional external indexes are derived accelerators only. SQLite
        # remains authoritative even when mirroring or querying fails.
        self.semantic_backend = semantic_backend

    @property
    def automatic_extraction_enabled(self) -> bool:
        return bool(getattr(self.semantic_backend, "automatic_extraction", False))

    @property
    def authoritative_backend_enabled(self) -> bool:
        return bool(getattr(self.semantic_backend, "authoritative_memory", False))

    def auto_extract_conversation(
        self,
        *,
        conversation_id: str,
        user_content: str,
        assistant_content: str,
    ) -> list[Memory]:
        """Persist safe candidates returned by the local Mem0 extractor."""
        extractor = getattr(self.semantic_backend, "extract_conversation", None)
        if not callable(extractor):
            return []
        # Explicit deterministic saves are committed synchronously by the
        # conversation service. Do not feed the same statement back through
        # Mem0 after the acknowledgement and create a duplicate memory.
        if assistant_content.strip().casefold().startswith("saved."):
            return []
        # Do not spend an external extraction request on greetings, lookups,
        # acknowledgements, or action questions.  Mem0 remains authoritative
        # for actual personal-fact statements, while this gate keeps routine
        # conversation below provider token limits.
        candidate_text = user_content.strip().lower()
        memory_markers = (
            "i am ", "i'm ", "my ", "i love ", "i like ", "i prefer ",
            "i live ", "i work ", "my friend", "my birthday", "remember ",
            "name is ", "project is ", "project ", "working on ", "developing ",
            "call me ", "please remember", "save the information", "works at ",
            "work on ",
        )
        if (
            "?" in candidate_text
            or re.match(r"^(what|who|why|when|where|how|do|did|can|could|is|are|am)\b", candidate_text)
        ):
            return []
        if not any(marker in candidate_text for marker in memory_markers):
            return []

        # Simple identity, relationship, work, and project statements are
        # deterministic. Persist them directly through Mem0 before invoking
        # its optional extractor; this avoids provider JSON failures for facts
        # that already have an unambiguous structure.
        if self.authoritative_backend_enabled:
            deterministic = _deterministic_fact(user_content)
            if deterministic:
                self.remember(
                    memory_type="fact",
                    content=deterministic,
                    source=MEMORY_SOURCE_MEM0_AUTO,
                    provenance=f"mem0:conversation:{conversation_id}:deterministic",
                    confidence=0.95,
                    inferred=False,
                    mirror=False,
                )
                return []

        try:
            candidates = extractor(
                [
                    {"role": "user", "content": user_content},
                    {"role": "assistant", "content": assistant_content},
                ],
                conversation_id=conversation_id,
            )
        except Exception:
            candidates = []

        # For short, unambiguous personal facts, preserve the fact even if
        # Mem0's optional extraction model returns malformed JSON or is
        # temporarily rate-limited. This still writes only through Mem0 OSS;
        # it is not a second memory authority.
        if self.authoritative_backend_enabled and not candidates:
            return []

        # Mem0 has already persisted these extracted records. Do not create a
        # second copy in SQLite or write them back into Mem0.
        if self.authoritative_backend_enabled:
            return []

        blocked = re.compile(
            r"(?i)\b(?:send|execute|approve|approved|authorize|permission|password|"
            r"api[ -]?key|secret|token|bank account|credit card)\b"
        )
        existing = {
            memory.content.casefold()
            for memory in self.recall_all(include_superseded=False)
        }
        saved: list[Memory] = []
        for content in candidates[:5]:
            normalized = str(content).strip()
            if (
                not normalized
                or len(normalized) > 500
                or blocked.search(normalized)
                or normalized.casefold() in existing
            ):
                continue
            memory = self.remember(
                memory_type="fact",
                content=normalized,
                source=MEMORY_SOURCE_MEM0_AUTO,
                provenance=f"mem0:conversation:{conversation_id}",
                confidence=0.75,
                inferred=True,
                mirror=False,
            )
            existing.add(normalized.casefold())
            saved.append(memory)
        return saved

    def initialize(self) -> None:
        if self.authoritative_backend_enabled:
            initializer = getattr(self.semantic_backend, "initialize", None)
            if callable(initializer):
                initializer()
            return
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
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS memory_conflicts (
                conflict_id TEXT PRIMARY KEY,
                memory_id_a TEXT NOT NULL,
                memory_id_b TEXT NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                resolution TEXT,
                created_at TEXT NOT NULL,
                resolved_at TEXT
            )
            """
        )
        self.state.execute(
            "CREATE INDEX IF NOT EXISTS idx_memory_conflicts_status "
            "ON memory_conflicts (status, created_at)"
        )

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
        mirror: bool = True,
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

        if self.authoritative_backend_enabled:
            writer = getattr(self.semantic_backend, "authoritative_add", None)
            if not callable(writer):
                raise RuntimeError("authoritative memory backend cannot write")
            return writer(memory)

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

        if mirror and self.semantic_backend is not None:
            try:
                add = getattr(self.semantic_backend, "add", None)
                if callable(add):
                    add(memory)
            except Exception:
                # A retrieval index must never turn a committed memory write
                # into a failed write, nor leak provider diagnostics here.
                pass

        return memory

    def recall(self, memory_id: str) -> Memory | None:
        if self.authoritative_backend_enabled:
            for memory in self.recall_all(include_superseded=True):
                if memory.memory_id == memory_id:
                    return memory
            return None
        row = self.state.fetch_one(
            self._SELECT + " WHERE memory_id = ?",
            (memory_id,),
        )

        if row is None:
            return None

        return self._row_to_memory(row)

    def recall_all(self, *, include_superseded: bool = True) -> list[Memory]:
        if self.authoritative_backend_enabled:
            getter = getattr(self.semantic_backend, "authoritative_recall_all", None)
            return list(getter()) if callable(getter) else []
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

    def invalidate(self, memory_id: str, *, reason: str) -> bool:
        """Retain an invalid record for history instead of deleting it."""
        if not reason.strip() or self.recall(memory_id) is None:
            return False
        now = self._now()
        self.state.execute(
            """
            UPDATE memories
            SET status = ?, provenance = ?, valid_to = ?, updated_at = ?
            WHERE memory_id = ?
            """,
            (MEMORY_STATUS_INVALIDATED, f"invalidated:{reason.strip()}", now, now, memory_id),
        )
        return True

    def mark_stale(self, memory_id: str, *, reason: str) -> bool:
        """Mark a record stale without silently changing or deleting it."""
        if not reason.strip() or self.recall(memory_id) is None:
            return False
        now = self._now()
        self.state.execute(
            """
            UPDATE memories
            SET status = ?, provenance = ?, updated_at = ?
            WHERE memory_id = ?
            """,
            (MEMORY_STATUS_STALE, f"stale:{reason.strip()}", now, memory_id),
        )
        return True

    def mark_stale_before(self, cutoff: str, *, reason: str) -> list[str]:
        """Apply an explicit, reviewable staleness policy to old active facts."""
        if not isinstance(cutoff, str) or not cutoff.strip() or not reason.strip():
            raise ValueError("cutoff and reason are required")
        rows = self.state.fetch_all(
            "SELECT memory_id FROM memories WHERE status = ? AND created_at < ?",
            (MEMORY_STATUS_ACTIVE, cutoff),
        )
        updated: list[str] = []
        for (memory_id,) in rows:
            if self.mark_stale(str(memory_id), reason=reason):
                updated.append(str(memory_id))
        return updated

    def revive(self, memory_id: str) -> bool:
        """Explicitly revive an invalidated or stale record."""
        existing = self.recall(memory_id)
        if existing is None or existing.status not in {
            MEMORY_STATUS_INVALIDATED,
            MEMORY_STATUS_STALE,
        }:
            return False
        now = self._now()
        self.state.execute(
            """
            UPDATE memories
            SET status = ?, provenance = ?, valid_to = NULL, updated_at = ?
            WHERE memory_id = ?
            """,
            (MEMORY_STATUS_ACTIVE, "revived_by_explicit_lifecycle_action", now, memory_id),
        )
        return True

    def consolidate(self, canonical_memory_id: str, duplicate_memory_ids: list[str]) -> list[str]:
        """Supersede active duplicates while preserving their source records."""
        canonical = self.recall(canonical_memory_id)
        if canonical is None or canonical.status != MEMORY_STATUS_ACTIVE:
            raise ValueError("canonical memory must exist and be active")
        now = self._now()
        consolidated: list[str] = []
        with self.state.transaction() as tx:
            for memory_id in sorted(set(duplicate_memory_ids)):
                if memory_id == canonical_memory_id:
                    continue
                row = tx.fetch_one("SELECT status FROM memories WHERE memory_id = ?", (memory_id,))
                if row is None or row[0] != MEMORY_STATUS_ACTIVE:
                    continue
                tx.execute(
                    """
                    UPDATE memories
                    SET status = ?, superseded_by = ?, provenance = ?, valid_to = ?, updated_at = ?
                    WHERE memory_id = ?
                    """,
                    (MEMORY_STATUS_SUPERSEDED, canonical_memory_id, "consolidated_duplicate", now, now, memory_id),
                )
                consolidated.append(memory_id)
        return consolidated

    def recall_at(self, as_of: str) -> list[Memory]:
        """Return records whose recorded validity includes an ISO-8601 time."""
        if not isinstance(as_of, str) or not as_of.strip():
            raise ValueError("as_of is required")
        rows = self.state.fetch_all(
            self._SELECT
            + " WHERE created_at <= ? AND (valid_to IS NULL OR valid_to > ?) "
            "ORDER BY created_at ASC, memory_id ASC",
            (as_of, as_of),
        )
        return [self._row_to_memory(row) for row in rows]

    def record_conflict(
        self,
        memory_id_a: str,
        memory_id_b: str,
        *,
        reason: str,
        conflict_id: str | None = None,
    ) -> MemoryConflict:
        """Record, rather than silently resolve, a contradiction."""
        if memory_id_a == memory_id_b:
            raise ValueError("a conflict requires two distinct memories")
        if not reason.strip() or self.recall(memory_id_a) is None or self.recall(memory_id_b) is None:
            raise ValueError("conflict needs two existing memories and a reason")
        now = self._now()
        conflict = MemoryConflict(
            conflict_id=conflict_id or f"memory-conflict-{uuid4().hex}",
            memory_id_a=memory_id_a,
            memory_id_b=memory_id_b,
            reason=reason.strip(),
            status="open",
            resolution=None,
            created_at=now,
            resolved_at=None,
        )
        self.state.execute(
            """
            INSERT INTO memory_conflicts (
                conflict_id, memory_id_a, memory_id_b, reason, status,
                resolution, created_at, resolved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                conflict.conflict_id,
                conflict.memory_id_a,
                conflict.memory_id_b,
                conflict.reason,
                conflict.status,
                conflict.resolution,
                conflict.created_at,
                conflict.resolved_at,
            ),
        )
        return conflict

    def list_conflicts(self, *, status: str = "open") -> list[MemoryConflict]:
        rows = self.state.fetch_all(
            """
            SELECT conflict_id, memory_id_a, memory_id_b, reason, status,
                   resolution, created_at, resolved_at
            FROM memory_conflicts WHERE status = ? ORDER BY created_at ASC, conflict_id ASC
            """,
            (status,),
        )
        return [MemoryConflict(*row) for row in rows]

    def resolve_conflict(self, conflict_id: str, *, resolution: str) -> bool:
        if not resolution.strip():
            raise ValueError("resolution is required")
        now = self._now()
        existing = self.state.fetch_one(
            "SELECT conflict_id FROM memory_conflicts WHERE conflict_id = ? AND status = 'open'",
            (conflict_id,),
        )
        if existing is None:
            return False
        self.state.execute(
            """
            UPDATE memory_conflicts
            SET status = 'resolved', resolution = ?, resolved_at = ?
            WHERE conflict_id = ?
            """,
            (resolution.strip(), now, conflict_id),
        )
        return True

    def forget(self, memory_id: str) -> bool:
        if self.authoritative_backend_enabled:
            if self.recall(memory_id) is None:
                return False
            deleter = getattr(self.semantic_backend, "authoritative_delete", None)
            return bool(deleter(memory_id)) if callable(deleter) else False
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
        if self.authoritative_backend_enabled:
            if self.recall(memory_id) is None:
                return False
            updater = getattr(self.semantic_backend, "authoritative_update", None)
            return bool(updater(memory_id, content)) if callable(updater) else False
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

        if self.authoritative_backend_enabled:
            finder = getattr(self.semantic_backend, "authoritative_search", None)
            memories = list(finder(query, limit=limit)) if callable(finder) else []
            return [
                MemoryMatch(
                    memory=memory,
                    score=1.0,
                    matched_terms=tuple(tokenize(query)),
                    semantic_score=1.0,
                    retrieval_strategy="mem0",
                )
                for memory in memories
                if memory_type is None or memory.memory_type == memory_type
            ][:limit]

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

    def search_hybrid(
        self,
        query: str,
        *,
        limit: int = 5,
        memory_type: str | None = None,
        include_superseded: bool = False,
        allow_sensitive: bool = False,
    ) -> list[MemoryMatch]:
        """Hybrid lexical + deterministic semantic retrieval over durable facts.

        The derived local index is rebuilt from authoritative Memory records for
        each query. It therefore never becomes a stale source of truth.
        """
        if self.authoritative_backend_enabled:
            return self.search_relevant(
                query,
                limit=limit,
                memory_type=memory_type,
                include_superseded=include_superseded,
            )

        from src.sandy.cognition.memory.semantic import LocalSemanticMemoryIndex

        candidates = self.recall_all(include_superseded=include_superseded)
        if memory_type is not None:
            candidates = [item for item in candidates if item.memory_type == memory_type]
        if not allow_sensitive:
            candidates = [
                item
                for item in candidates
                if item.sensitivity == MEMORY_SENSITIVITY_NORMAL
            ]
        if self.semantic_backend is not None:
            try:
                search = getattr(self.semantic_backend, "search", None)
                ranked = search(query, limit=limit) if callable(search) else []
                by_id = {item.memory_id: item for item in candidates}
                derived: list[MemoryMatch] = []
                for memory_id, score in ranked:
                    memory = by_id.get(str(memory_id))
                    if memory is not None:
                        derived.append(
                            MemoryMatch(
                                memory=memory,
                                score=float(score),
                                matched_terms=(),
                                semantic_score=float(score),
                                retrieval_strategy="mem0",
                            )
                        )
                if derived:
                    return derived[:limit]
            except Exception:
                # Fall back to the deterministic local index if the derived
                # provider is unavailable, stale, or incompatible.
                pass
        return LocalSemanticMemoryIndex(candidates).search(query, limit=limit)
