"""Provider-neutral deterministic semantic retrieval for Phase 3.

This local fallback is intentionally ephemeral. A future external embedding
provider may implement the same ranking contract without becoming memory truth.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Protocol, Sequence, TypeAlias

from .memory import Memory, MemoryMatch, tokenize


_ALIASES = (
    ("project", "work", "initiative"),
    ("profession", "job", "career", "role"),
    ("friend", "pal", "buddy"),
    ("colleague", "coworker", "teammate"),
    ("hobby", "pastime", "interest"),
)


Embedding: TypeAlias = Counter[str] | Sequence[float]


class SemanticEmbedder(Protocol):
    """Replaceable local/external embedding boundary; never memory authority."""

    def embed(self, text: str) -> Embedding: ...


class DeterministicSemanticEmbedder:
    """Dependency-free local fallback used until an external provider is wired."""

    def embed(self, text: str) -> Counter[str]:
        return _vector(text)


def _vector(text: str) -> Counter[str]:
    tokens = tokenize(text)
    values: Counter[str] = Counter(tokens)
    token_set = set(tokens)
    for group in _ALIASES:
        if token_set.intersection(group):
            for alias in group:
                values[alias] += 0.45
    return values


def _cosine(left: Embedding, right: Embedding) -> float:
    if not left or not right:
        return 0.0
    if not isinstance(left, Counter) and not isinstance(right, Counter):
        if len(left) != len(right):
            return 0.0
        dot = sum(float(a) * float(b) for a, b in zip(left, right))
        if dot <= 0:
            return 0.0
        left_norm = math.sqrt(sum(float(value) ** 2 for value in left))
        right_norm = math.sqrt(sum(float(value) ** 2 for value in right))
        return dot / (left_norm * right_norm) if left_norm and right_norm else 0.0
    if isinstance(left, Counter) != isinstance(right, Counter):
        return 0.0
    dot = sum(left[key] * right.get(key, 0.0) for key in left)
    if dot <= 0:
        return 0.0
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    return dot / (left_norm * right_norm)


@dataclass(frozen=True)
class LocalSemanticMemoryIndex:
    """Rebuildable local index with inspectable lexical/semantic scores."""

    memories: list[Memory]
    embedder: SemanticEmbedder = DeterministicSemanticEmbedder()

    def search(self, query: str, *, limit: int = 5) -> list[MemoryMatch]:
        if not isinstance(query, str) or not query.strip() or limit <= 0:
            return []
        query_vector = self.embedder.embed(query)
        query_tokens = set(tokenize(query))
        results: list[MemoryMatch] = []
        for memory in self.memories:
            content_tokens = set(tokenize(memory.content))
            overlap = len(query_tokens & content_tokens)
            union = len(query_tokens | content_tokens)
            lexical = overlap * 2.0 + ((overlap / union) * 5.0 if union else 0.0)
            semantic = _cosine(query_vector, self.embedder.embed(memory.content))
            if lexical <= 0 and semantic < 0.16:
                continue
            score = lexical * 0.72 + semantic * 8.0 * 0.28
            strategy = "hybrid" if lexical > 0 and semantic > 0 else (
                "lexical" if lexical > 0 else "semantic"
            )
            results.append(
                MemoryMatch(
                    memory=memory,
                    score=round(score, 6),
                    matched_terms=tuple(sorted(query_tokens & content_tokens)),
                    lexical_score=round(lexical, 6),
                    semantic_score=round(semantic, 6),
                    retrieval_strategy=strategy,
                )
            )
        results.sort(key=lambda item: (-item.score, item.memory.memory_id))
        return results[:limit]
