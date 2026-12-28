"""Phase 3 Stages 3/4 — hybrid grounding and auditable memory lifecycle."""

from __future__ import annotations

from src.sandy.cognition.context.grounding import (
    GroundingRequest,
    MemoryGroundingService,
)
from src.sandy.cognition.memory import (
    MEMORY_SENSITIVITY_RESTRICTED,
    MEMORY_STATUS_ACTIVE,
    MEMORY_STATUS_INVALIDATED,
    MEMORY_STATUS_STALE,
    MEMORY_STATUS_SUPERSEDED,
    MemoryStore,
)


def test_hybrid_retrieval_finds_bounded_semantic_alias_and_reports_scores(
    memory_store: MemoryStore,
) -> None:
    saved = memory_store.remember(
        "fact",
        "Your profession is software engineering.",
        source="explicit",
    )

    matches = memory_store.search_hybrid("What is my career?", limit=3)

    assert matches and matches[0].memory.memory_id == saved.memory_id
    assert matches[0].semantic_score is not None and matches[0].semantic_score > 0
    assert matches[0].retrieval_strategy in {"semantic", "hybrid"}

    grounded = MemoryGroundingService(memory_store).ground(
        GroundingRequest("request-career", "conversation-career", "What is my career?")
    )
    assert grounded[0].retrieval_strategy in {"semantic", "hybrid"}
    assert grounded[0].semantic_score is not None


def test_hybrid_grounding_excludes_restricted_memory_by_default(
    memory_store: MemoryStore,
) -> None:
    public = memory_store.remember("fact", "My hobby is painting.", source="explicit")
    memory_store.remember(
        "fact",
        "My hobby is private painting records.",
        source="explicit",
        sensitivity=MEMORY_SENSITIVITY_RESTRICTED,
    )

    grounded = MemoryGroundingService(memory_store).ground(
        GroundingRequest("request-hybrid", "conversation-hybrid", "What is my hobby?")
    )

    assert [item.memory_id for item in grounded] == [public.memory_id]
    assert grounded[0].confidence is None


def test_lifecycle_invalidate_stale_revive_and_temporal_history(
    memory_store: MemoryStore,
) -> None:
    old = memory_store.remember(
        "fact",
        "My current project is Project Alpha.",
        source="explicit",
        created_at="2025-01-01T00:00:00+00:00",
        valid_from="2025-01-01T00:00:00+00:00",
    )
    assert memory_store.invalidate(old.memory_id, reason="user corrected project")
    invalidated = memory_store.recall(old.memory_id)
    assert invalidated is not None and invalidated.status == MEMORY_STATUS_INVALIDATED
    assert old.memory_id in {item.memory_id for item in memory_store.recall_at("2025-06-01T00:00:00+00:00")}
    assert memory_store.revive(old.memory_id)
    revived = memory_store.recall(old.memory_id)
    assert revived is not None and revived.status == MEMORY_STATUS_ACTIVE
    assert memory_store.mark_stale(old.memory_id, reason="needs reconfirmation")
    assert memory_store.recall(old.memory_id).status == MEMORY_STATUS_STALE
    older = memory_store.remember(
        "fact",
        "An older preference.",
        source="explicit",
        created_at="2024-01-01T00:00:00+00:00",
    )
    assert memory_store.mark_stale_before(
        "2025-01-01T00:00:00+00:00", reason="retention review"
    ) == [older.memory_id]


def test_consolidation_and_conflict_lifecycle_preserve_evidence(
    memory_store: MemoryStore,
) -> None:
    canonical = memory_store.remember("fact", "Your hobby is painting.", source="explicit")
    duplicate = memory_store.remember("fact", "Your hobby is painting art.", source="explicit")
    other = memory_store.remember("fact", "Your hobby is sketching.", source="explicit")

    assert memory_store.consolidate(canonical.memory_id, [duplicate.memory_id]) == [duplicate.memory_id]
    duplicate_after = memory_store.recall(duplicate.memory_id)
    assert duplicate_after is not None
    assert duplicate_after.status == MEMORY_STATUS_SUPERSEDED
    assert duplicate_after.superseded_by == canonical.memory_id

    conflict = memory_store.record_conflict(
        canonical.memory_id,
        other.memory_id,
        reason="two records claim an exclusive favorite hobby",
    )
    assert [item.conflict_id for item in memory_store.list_conflicts()] == [conflict.conflict_id]
    assert memory_store.resolve_conflict(conflict.conflict_id, resolution="user confirmed both are hobbies")
    assert memory_store.list_conflicts() == []
    assert memory_store.list_conflicts(status="resolved")[0].resolution == "user confirmed both are hobbies"
