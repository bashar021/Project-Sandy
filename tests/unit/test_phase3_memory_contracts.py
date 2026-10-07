"""Phase 3 Stage 1 — additive memory metadata and migration contracts."""

from __future__ import annotations

from pathlib import Path

from src.sandy.cognition.memory import MEMORY_SENSITIVITY_SENSITIVE, MemoryStore
from src.sandy.core.configuration import SandyConfig
from src.sandy.infrastructure.persistence import (
    PersistenceService,
    REQUIRED_SCHEMA_VERSION,
    SandyState,
)


def test_phase3_schema_is_current_and_migration_is_idempotent(tmp_path: Path) -> None:
    state = SandyState(tmp_path / "sandy.db")
    state.initialize()
    persistence = PersistenceService(state, SandyConfig(data_dir=tmp_path))
    persistence.initialize()

    assert REQUIRED_SCHEMA_VERSION == 3
    assert persistence.get_schema_version() == 3
    assert persistence.migrate().applied == []


def test_phase3_memory_metadata_round_trips_and_relevance_remains_compatible(
    tmp_path: Path,
) -> None:
    state = SandyState(tmp_path / "sandy.db")
    state.initialize()
    persistence = PersistenceService(state, SandyConfig(data_dir=tmp_path))
    persistence.initialize()
    store = MemoryStore(state)
    store.initialize()

    saved = store.remember(
        memory_type="fact",
        content="The user's current project is Project Orion.",
        source="user",
        provenance="confirmed_in_conversation",
        confidence=1.0,
        sensitivity=MEMORY_SENSITIVITY_SENSITIVE,
        valid_from="2026-10-07T00:00:00+00:00",
    )
    loaded = store.recall(saved.memory_id)

    assert loaded is not None
    assert loaded.provenance == "confirmed_in_conversation"
    assert loaded.confidence == 1.0
    assert loaded.sensitivity == MEMORY_SENSITIVITY_SENSITIVE
    assert loaded.inferred is False
    assert loaded.valid_from == "2026-10-07T00:00:00+00:00"
    matches = store.search_relevant("What is my current project?")
    assert matches and matches[0].memory.memory_id == saved.memory_id


def test_phase3_memory_contract_rejects_invalid_confidence_or_sensitivity(
    memory_store: MemoryStore,
) -> None:
    try:
        memory_store.remember("fact", "bad confidence", confidence=1.1)
    except ValueError as exc:
        assert "confidence" in str(exc)
    else:
        raise AssertionError("invalid confidence was accepted")

    try:
        memory_store.remember("fact", "bad sensitivity", sensitivity="public")
    except ValueError as exc:
        assert "sensitivity" in str(exc)
    else:
        raise AssertionError("invalid sensitivity was accepted")


def test_explain_memory_returns_safe_lifecycle_metadata(
    memory_store: MemoryStore,
) -> None:
    saved = memory_store.remember(
        "fact",
        "My current project is Project Orion.",
        source="explicit",
        provenance="confirmed_in_conversation",
        confidence=1.0,
        valid_from="2026-10-07T00:00:00+00:00",
    )

    explanation = memory_store.explain_memory(saved.memory_id)

    assert explanation is not None
    assert explanation.memory_id == saved.memory_id
    assert explanation.provenance == "confirmed_in_conversation"
    assert explanation.confidence == 1.0
    assert explanation.inferred is False
    assert "reasoning" not in explanation.to_dict()
