from dataclasses import dataclass

from sandy.cognition.context.grounding import (
    GroundingRequest,
    MemoryGroundingService,
    _expand_preference_query,
)


def test_preference_query_expands_favorite_prefer_like() -> None:
    expanded = _expand_preference_query(
        "Which programming language do I prefer?"
    )

    assert "favorite" in expanded
    assert "prefer" in expanded
    assert "like" in expanded
    assert "programming" in expanded
    assert "language" in expanded


def test_favorite_query_expands_to_preference_aliases() -> None:
    expanded = _expand_preference_query(
        "What's my favorite programming language?"
    )

    assert "favorite" in expanded
    assert "prefer" in expanded
    assert "like" in expanded


def test_like_query_expands_to_preference_aliases() -> None:
    expanded = _expand_preference_query(
        "What programming language do I like?"
    )

    assert "favorite" in expanded
    assert "prefer" in expanded
    assert "like" in expanded


def test_non_preference_query_is_unchanged() -> None:
    query = "What is the weather today?"

    assert _expand_preference_query(query) == query


@dataclass
class FakeMemory:
    memory_id: str
    content: str
    source: str = "memory"
    memory_type: str = "fact"
    created_at: str | None = None


@dataclass
class FakeMatch:
    memory: FakeMemory
    score: float
    matched_terms: tuple[str, ...]


class RecordingMemoryStore:
    def __init__(self) -> None:
        self.queries: list[str] = []

    def search_relevant(self, query: str, *, limit: int = 5):
        self.queries.append(query)

        return [
            FakeMatch(
                memory=FakeMemory(
                    memory_id="memory-python",
                    content="My favorite programming language is Python.",
                ),
                score=15.5,
                matched_terms=("favorite", "language", "programm"),
            )
        ][:limit]


def test_grounding_uses_expanded_preference_query() -> None:
    store = RecordingMemoryStore()
    service = MemoryGroundingService(store)

    request = GroundingRequest(
        request_id="request-1",
        conversation_id="conversation-1",
        query="Which programming language do I prefer?",
    )

    results = service.ground(request, limit=5)

    assert len(results) == 1
    assert results[0].content == (
        "My favorite programming language is Python."
    )

    assert len(store.queries) == 1

    search_query = store.queries[0]
    assert "programming" in search_query
    assert "language" in search_query
    assert "favorite" in search_query
    assert "prefer" in search_query
    assert "like" in search_query


def test_grounding_keeps_original_query_for_non_preference_question() -> None:
    store = RecordingMemoryStore()
    service = MemoryGroundingService(store)

    query = "Where do I live?"

    request = GroundingRequest(
        request_id="request-2",
        conversation_id="conversation-1",
        query=query,
    )

    service.ground(request, limit=5)

    assert store.queries == [query]