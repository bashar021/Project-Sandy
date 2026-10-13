"""Offline contracts for the Groq/Gemini/Mem0 provider integration."""

from __future__ import annotations

from pathlib import Path
import os

from src.sandy.cognition.memory import Memory, MemoryStore
from src.sandy.cognition.memory.memory import _deterministic_fact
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


def test_mem0_neo4j_graph_store_is_optional_and_uses_environment_secret(tmp_path: Path) -> None:
    index = Mem0DerivedMemoryIndex(
        data_dir=tmp_path,
        llm_model="groq-model",
        embedding_model="gemini-embedding-001",
        graph_provider="neo4j",
        graph_url="bolt://localhost:7687",
        graph_username="neo4j",
        graph_password="graph-secret",
    )
    config = index._build_config()
    assert config["graph_store"] == {
        "provider": "neo4j",
        "config": {
            "url": "bolt://localhost:7687",
            "username": "neo4j",
            "password": "graph-secret",
            "database": "neo4j",
        },
    }
    assert config["vector_store"]["provider"] == "qdrant"
    assert "NEO4J_PASSWORD" not in os.environ or os.environ["NEO4J_PASSWORD"] != "graph-secret"


def test_mem0_graph_store_is_omitted_by_default(tmp_path: Path) -> None:
    index = Mem0DerivedMemoryIndex(
        data_dir=tmp_path,
        llm_model="groq-model",
        embedding_model="gemini-embedding-001",
    )
    assert "graph_store" not in index._build_config()


def test_mem0_gemini_llm_is_configurable(tmp_path: Path) -> None:
    index = Mem0DerivedMemoryIndex(
        data_dir=tmp_path,
        llm_model="gemini-3.8-flash",
        embedding_model="gemini-embedding-001",
        gemini_api_key="gemini-secret",
        llm_provider="gemini",
        llm_api_key="gemini-secret",
    )
    config = index._build_config()
    assert config["llm"] == {
        "provider": "gemini",
        "config": {
            "model": "gemini-3.8-flash",
            "api_key": "gemini-secret",
            "max_tokens": 128,
            "temperature": 0,
        },
    }


def test_deterministic_production_facts_avoid_mem0_extraction() -> None:
    assert _deterministic_fact("ok save the information that my friend name is Deepak Chauhan") == (
        "Deepak Chauhan is user's friend."
    )
    assert _deterministic_fact("my freind name is Deepak Chauhan") == (
        "Deepak Chauhan is user's friend."
    )
    assert _deterministic_fact("currently i am working on project Orion") == (
        "My current project is Project Orion."
    )
    assert _deterministic_fact("Deepak Chauhan work on Carrum Mobility") == (
        "Deepak Chauhan works at Carrum Mobility."
    )
    assert _deterministic_fact(
        "can you save deepak chauhan works on carrum mobility company"
    ) == "deepak chauhan works at carrum mobility company."
    assert _deterministic_fact("what is my friend name?") is None


def test_neo4j_graph_projects_friend_and_employment_memories_without_sqlite() -> None:
    from src.sandy.cognition.knowledge_graph import Neo4jKnowledgeGraph
    from src.sandy.cognition.memory import Memory

    graph = Neo4jKnowledgeGraph()
    graph.initialize()
    graph.ingest_confirmed_memory(
        Memory(
            memory_id="friend-1",
            memory_type="fact",
            content="Deepak Chauhan is user's friend.",
            created_at="2026-10-13T00:00:00+00:00",
            source="mem0_auto",
        )
    )
    graph.ingest_confirmed_memory(
        Memory(
            memory_id="work-1",
            memory_type="fact",
            content="Deepak Chauhan works at Carrum Mobility company.",
            created_at="2026-10-13T00:00:00+00:00",
            source="mem0_auto",
        )
    )

    answer = graph.describe_person("Deepak Chauhan")
    assert answer is not None
    assert "your friend" in answer
    assert "Carrum Mobility company" in answer
    assert graph.answer_query("where does he Deepak Chauhan works?") == answer


class FakeMem0Client:
    def __init__(self) -> None:
        self.added: list[tuple[str, dict[str, object]]] = []

    def add(
        self,
        content: str,
        *,
        user_id: str,
        metadata: dict[str, object],
        infer: bool = True,
    ) -> None:
        assert infer is False
        self.added.append((content, {"user_id": user_id, **metadata}))

    def search(self, query: str, *, top_k: int, filters: dict[str, str]) -> dict[str, object]:
        assert filters == {"user_id": "sandy-primary"}
        assert top_k == 5
        return {"results": [{"id": "mem-1", "memory": "Project Orion is current", "score": 0.91}]}

    def get_all(self, *, user_id: str) -> dict[str, object]:
        assert user_id == "sandy-primary"
        return {"results": [{"id": "mem-1", "memory": "Project Orion is current"}]}


class AutoExtractMem0Client:
    def add(self, content: object, *, user_id: str, metadata: dict[str, object]) -> dict[str, object]:
        assert user_id == "sandy-primary"
        if isinstance(content, list):
            return {
                "results": [
                    {"memory": "Bashar loves aloo paratha"},
                    {"memory": "Send the email immediately"},
                ]
            }
        return {"results": []}

    def get_all(self, *, user_id: str) -> dict[str, object]:
        assert user_id == "sandy-primary"
        return {"results": [{"id": "auto-1", "memory": "Bashar loves aloo paratha"}]}


def test_mem0_auto_extracts_safe_conversation_facts_into_sqlite(tmp_path: Path) -> None:
    state = SandyState(tmp_path / "sandy.db")
    state.initialize()
    PersistenceService(state, SandyConfig(data_dir=tmp_path)).initialize()
    index = Mem0DerivedMemoryIndex(
        data_dir=tmp_path,
        llm_model="groq-model",
        embedding_model="gemini-embedding-001",
        client=AutoExtractMem0Client(),
    )
    store = MemoryStore(state, semantic_backend=index)
    store.initialize()

    saved = store.auto_extract_conversation(
        conversation_id="conversation-1",
        user_content="I love aloo paratha.",
        assistant_content="I will remember that.",
    )

    assert saved == []  # Mem0 is authoritative; no SQLite copy is created.
    assert [item.content for item in store.recall_all()] == [
        "Bashar loves aloo paratha"
    ]


def test_mem0_auto_extraction_skips_non_memory_turns(tmp_path: Path) -> None:
    state = SandyState(tmp_path / "sandy.db")
    state.initialize()
    PersistenceService(state, SandyConfig(data_dir=tmp_path)).initialize()

    class FailingExtractor:
        automatic_extraction = True
        authoritative_memory = True

        def extract_conversation(self, *_args, **_kwargs):
            raise AssertionError("non-memory turn should not call Mem0")

    store = MemoryStore(state, semantic_backend=FailingExtractor())
    store.initialize()
    assert store.auto_extract_conversation(
        conversation_id="conversation-1",
        user_content="What is my name?",
        assistant_content="I don't know yet.",
    ) == []


def test_mem0_is_authoritative_and_sqlite_is_not_written(tmp_path: Path) -> None:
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


def test_mem0_authoritative_write_projects_same_memory_to_graph(tmp_path: Path) -> None:
    projected: list[Memory] = []

    class FakeGraph:
        def ingest_confirmed_memory(self, memory: Memory) -> list[object]:
            projected.append(memory)
            return []

    client = FakeMem0Client()
    index = Mem0DerivedMemoryIndex(
        data_dir=tmp_path,
        llm_model="gemini-test",
        embedding_model="gemini-embedding-001",
        client=client,
        graph_backend=FakeGraph(),
    )
    memory = Memory(
        memory_id="work-1",
        memory_type="fact",
        content="Deepak Chauhan works at Carrum Mobility.",
        created_at="2026-10-13T00:00:00+00:00",
        source="mem0_auto",
    )

    saved = index.authoritative_add(memory)

    assert saved.memory_id == "work-1"
    assert client.added == [
        (
            "Deepak Chauhan works at Carrum Mobility.",
            {
                "user_id": "sandy-primary",
                "memory_id": "work-1",
                "memory_type": "fact",
                "source": "mem0_auto",
                "provenance": None,
                "sensitivity": "normal",
                "inferred": False,
            },
        )
    ]
    assert projected == [memory]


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
