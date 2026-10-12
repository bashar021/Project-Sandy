"""Offline contracts for the Groq/Gemini/Mem0 provider integration."""

from __future__ import annotations

from pathlib import Path

from src.sandy.cognition.memory import MemoryStore
from src.sandy.core.configuration import SandyConfig
from src.sandy.core.configuration.config import ConfigurationError, get_config
from src.sandy.infrastructure.persistence import PersistenceService, SandyState
from src.sandy.providers.embeddings import GeminiEmbeddingProvider
from src.sandy.providers.models import (
    GroqAdapter,
    ModelMessage,
    ModelProviderConfig,
    ModelRole,
)
from src.sandy.providers.memory import Mem0DerivedMemoryIndex


def test_groq_adapter_normalizes_openai_compatible_response() -> None:
    seen: dict[str, object] = {}

    def fake_call(payload: dict[str, object]) -> dict[str, object]:
        seen.update(payload)
        return {
            "choices": [{"message": {"content": "hello"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 2, "completion_tokens": 3, "total_tokens": 5},
        }

    adapter = GroqAdapter(
        ModelProviderConfig(provider="groq", model_name="test-model"),
        api_key="secret-not-persisted",
        generate_fn=fake_call,
    )
    result = adapter.generate([ModelMessage(role=ModelRole.USER, content="hi")])
    assert result.content == "hello"
    assert result.provider == "groq"
    assert result.usage is not None and result.usage.total_tokens == 5
    assert seen["model"] == "test-model"
    assert seen["stream"] is False


def test_groq_key_accepts_documented_name_and_typo_alias(monkeypatch) -> None:
    from src.sandy.providers.models.configuration import groq_api_key_from_env

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("GRQ_API_KEY", "compat-key")
    assert groq_api_key_from_env() == "compat-key"


def test_personal_release_rejects_ollama(monkeypatch) -> None:
    monkeypatch.setenv("SANDY_RELEASE_PROFILE", "personal-local-v1")
    monkeypatch.setenv("MODEL_PROVIDER", "ollama")
    try:
        get_config()
    except ConfigurationError as exc:
        assert "Ollama has been removed" in str(exc)
    else:
        raise AssertionError("personal release accepted retired Ollama provider")


def test_gemini_embedding_is_injectable_and_vector_based() -> None:
    calls: list[tuple[str, str, str]] = []

    def fake_embed(text: str, model: str, key: str) -> list[float]:
        calls.append((text, model, key))
        return [1.0, 0.0, 0.5]

    provider = GeminiEmbeddingProvider(
        model="gemini-embedding-001", api_key="gemini-secret", embed_fn=fake_embed
    )
    assert provider.embed("Project Orion") == [1.0, 0.0, 0.5]
    assert calls == [("Project Orion", "gemini-embedding-001", "gemini-secret")]


class FakeMem0Client:
    def __init__(self) -> None:
        self.added: list[tuple[str, dict[str, object]]] = []

    def add(self, content: str, *, user_id: str, metadata: dict[str, object]) -> None:
        self.added.append((content, {"user_id": user_id, **metadata}))

    def search(self, query: str, *, top_k: int, filters: dict[str, str]) -> dict[str, object]:
        assert filters == {"user_id": "sandy-primary"}
        assert top_k == 5
        return {"results": [{"metadata": {"memory_id": "mem-1"}, "score": 0.91}]}


def test_mem0_is_derived_and_sqlite_remains_authoritative(tmp_path: Path) -> None:
    state = SandyState(tmp_path / "sandy.db")
    state.initialize()
    PersistenceService(state, SandyConfig(data_dir=tmp_path)).initialize()
    client = FakeMem0Client()
    index = Mem0DerivedMemoryIndex(
        data_dir=tmp_path,
        llm_model="groq-model",
        embedding_model="gemini-embedding-001",
        client=client,
    )
    store = MemoryStore(state, semantic_backend=index)
    store.initialize()
    saved = store.remember("fact", "Project Orion is current", memory_id="mem-1")
    assert saved.memory_id == "mem-1"
    assert client.added[0][1]["memory_id"] == "mem-1"
    results = store.search_hybrid("current project")
    assert results[0].memory.memory_id == "mem-1"
    assert results[0].retrieval_strategy == "mem0"


def test_mem0_failure_does_not_fail_authoritative_memory_write(tmp_path: Path) -> None:
    state = SandyState(tmp_path / "sandy.db")
    state.initialize()
    PersistenceService(state, SandyConfig(data_dir=tmp_path)).initialize()

    class BrokenIndex:
        def add(self, memory: object) -> None:
            raise RuntimeError("provider unavailable")

    store = MemoryStore(state, semantic_backend=BrokenIndex())
    store.initialize()
    saved = store.remember("fact", "SQLite remains the source of truth")
    assert store.recall(saved.memory_id) is not None

