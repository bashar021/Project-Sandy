"""Mem0 adapter behind Sandy's authoritative memory boundary."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
import os
from pathlib import Path
from typing import Any
from uuid import uuid4

from src.sandy.cognition.memory.memory import (
    MEMORY_SENSITIVITY_NORMAL,
    Memory,
)


class Mem0DerivedMemoryIndex:
    """Local Mem0 OSS memory authority for the Mem0-enabled release.

    ``client`` is injectable so repository tests never need the optional Mem0
    package or a live provider. The default client is created lazily and uses a
    local Qdrant path when Mem0 is installed.
    """

    provider_name = "mem0"
    automatic_extraction = True
    authoritative_memory = True

    def __init__(
        self,
        *,
        data_dir: Path,
        llm_model: str,
        embedding_model: str,
        groq_api_key: str | None = None,
        gemini_api_key: str | None = None,
        graph_provider: str = "",
        graph_url: str = "",
        graph_username: str = "",
        graph_database: str = "neo4j",
        graph_password: str | None = None,
        llm_provider: str = "gemini",
        llm_api_key: str | None = None,
        graph_backend: Any | None = None,
        client: Any | None = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.llm_model = llm_model
        self.embedding_model = embedding_model
        self.groq_api_key = groq_api_key
        self.gemini_api_key = gemini_api_key
        self.graph_provider = graph_provider.strip().lower()
        self.graph_url = graph_url.strip()
        self.graph_username = graph_username.strip()
        self.graph_database = graph_database.strip() or "neo4j"
        self.graph_password = graph_password
        self.llm_provider = llm_provider.strip().lower()
        self.llm_api_key = llm_api_key
        self.graph_backend = graph_backend
        self._client = client

    def _build_config(self) -> dict[str, Any]:
        config: dict[str, Any] = {
            "llm": {
                "provider": self.llm_provider,
                "config": {
                    "model": self.llm_model,
                    "api_key": self.llm_api_key,
                    "max_tokens": 128,
                    "temperature": 0,
                },
            },
            "embedder": {
                "provider": "gemini",
                "config": {
                    "model": self.embedding_model,
                    "api_key": self.gemini_api_key,
                    "embedding_dims": 1536,
                },
            },
            "vector_store": {
                "provider": "qdrant",
                "config": {
                    "path": str(self.data_dir / "mem0-index"),
                    "collection_name": "sandy_memories",
                    "embedding_model_dims": 1536,
                },
            },
        }
        if self.graph_provider:
            if self.graph_provider != "neo4j":
                raise RuntimeError("SANDY_MEM0_GRAPH_PROVIDER must be neo4j when enabled")
            if not self.graph_url or not self.graph_username or not self.graph_password:
                raise RuntimeError(
                    "Neo4j graph memory requires NEO4J_URL, NEO4J_USERNAME, and NEO4J_PASSWORD"
                )
            config["graph_store"] = {
                "provider": "neo4j",
                "config": {
                    "url": self.graph_url,
                    "username": self.graph_username,
                    "password": self.graph_password,
                    "database": self.graph_database,
                },
            }
        return config

    @property
    def client(self) -> Any:
        if self._client is None:
            self._configure_process_env()
            try:
                from mem0 import Memory
            except ImportError as exc:
                raise RuntimeError(
                    "mem0ai is required when SANDY_MEMORY_PROVIDER=mem0"
                ) from exc
            if not self.gemini_api_key:
                raise RuntimeError("GEMINI_API_KEY is required for Mem0 embeddings")
            if self.llm_provider not in {"gemini", "groq"}:
                raise RuntimeError("SANDY_MEM0_LLM_PROVIDER must be gemini or groq")
            if not self.llm_api_key:
                raise RuntimeError(
                    f"the API key for Mem0 LLM provider {self.llm_provider!r} is missing"
                )
            self._client = Memory.from_config(self._build_config())
        return self._client

    def _configure_process_env(self) -> None:
        """Keep Mem0's package-level state inside Sandy's selected data root."""
        mem0_dir = self.data_dir / "mem0-runtime"
        mem0_dir.mkdir(parents=True, exist_ok=True)
        os.environ["MEM0_DIR"] = str(mem0_dir)
        # Sandy's operational privacy policy does not permit third-party
        # telemetry from a local memory index unless explicitly redesigned.
        os.environ["MEM0_TELEMETRY"] = "False"

    def validate_configuration(self) -> None:
        """Validate explicit Mem0 mode without making a provider request."""
        if not self.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is required for Mem0 embeddings")
        if self.llm_provider not in {"gemini", "groq"}:
            raise RuntimeError("SANDY_MEM0_LLM_PROVIDER must be gemini or groq")
        if not self.llm_api_key:
            raise RuntimeError(
                f"the API key for Mem0 LLM provider {self.llm_provider!r} is missing"
            )
        self._configure_process_env()
        try:
            import mem0  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "mem0ai is required when SANDY_MEMORY_PROVIDER=mem0"
            ) from exc

    def add(self, memory: Memory) -> None:
        """Mirror one committed, non-sensitive fact best-effort."""
        if memory.sensitivity != MEMORY_SENSITIVITY_NORMAL:
            return
        self.client.add(
            memory.content,
            user_id="sandy-primary",
            metadata={
                "memory_id": memory.memory_id,
                "memory_type": memory.memory_type,
                "source": memory.source,
            },
        )

    @staticmethod
    def _rows(response: Any) -> list[Mapping[str, Any]]:
        rows = response.get("results", response) if isinstance(response, Mapping) else response
        if isinstance(rows, Mapping):
            rows = [rows]
        return [row for row in (rows or []) if isinstance(row, Mapping)]

    @staticmethod
    def _memory_from_row(row: Mapping[str, Any]) -> Memory:
        content = str(row.get("memory") or row.get("text") or row.get("content") or "").strip()
        metadata = row.get("metadata") if isinstance(row.get("metadata"), Mapping) else {}
        created = str(row.get("created_at") or datetime.now(timezone.utc).isoformat())
        return Memory(
            memory_id=str(row.get("id") or metadata.get("memory_id") or f"mem0-{uuid4().hex}"),
            memory_type=str(metadata.get("memory_type") or "fact"),
            content=content,
            created_at=created,
            source=str(metadata.get("source") or "mem0"),
            provenance=str(metadata.get("provenance") or "mem0:local"),
            confidence=float(row.get("score")) if row.get("score") is not None else None,
            sensitivity=str(metadata.get("sensitivity") or MEMORY_SENSITIVITY_NORMAL),
            inferred=bool(metadata.get("inferred", True)),
        )

    def authoritative_add(self, memory: Memory) -> Memory:
        """Write memory through Mem0 and project structured facts to Neo4j."""
        response = self.client.add(
            memory.content,
            user_id="sandy-primary",
            infer=False,
            metadata={
                "memory_id": memory.memory_id,
                "memory_type": memory.memory_type,
                "source": memory.source,
                "provenance": memory.provenance,
                "sensitivity": memory.sensitivity,
                "inferred": memory.inferred,
            },
        )
        if self.graph_backend is not None:
            self.graph_backend.ingest_confirmed_memory(memory)
        rows = self._rows(response)
        return self._memory_from_row(rows[0]) if rows else memory

    def authoritative_recall_all(self) -> list[Memory]:
        getter = getattr(self.client, "get_all", None)
        if not callable(getter):
            return []
        try:
            # Mem0 OSS 2.x rejects top-level entity arguments for get_all;
            # filters is also the compatible form for older releases.
            response = getter(filters={"user_id": "sandy-primary"})
        except (TypeError, ValueError):
            # Keep compatibility with older Mem0 builds that only expose the
            # entity-specific signature.
            response = getter(user_id="sandy-primary")
        return [memory for row in self._rows(response) if (memory := self._memory_from_row(row)).content]

    def authoritative_search(self, query: str, *, limit: int = 5) -> list[Memory]:
        response = self.client.search(
            query,
            top_k=limit,
            filters={"user_id": "sandy-primary"},
        )
        return [memory for row in self._rows(response) if (memory := self._memory_from_row(row)).content][:limit]

    def authoritative_delete(self, memory_id: str) -> bool:
        deleter = getattr(self.client, "delete", None)
        if not callable(deleter):
            return False
        deleter(memory_id)
        return True

    def authoritative_update(self, memory_id: str, content: str) -> bool:
        updater = getattr(self.client, "update", None)
        if not callable(updater):
            return False
        try:
            updater(memory_id, data=content)
        except TypeError:
            updater(memory_id, content)
        return True

    def extract_conversation(
        self, messages: list[dict[str, str]], *, conversation_id: str
    ) -> list[str]:
        """Let local Mem0 extract candidate facts from a completed chat turn."""
        if not messages:
            return []
        response = self.client.add(
            messages,
            user_id="sandy-primary",
            metadata={
                "source": "sandy_conversation_auto",
                "conversation_id": conversation_id,
            },
        )
        rows = response.get("results", response) if isinstance(response, Mapping) else response
        if isinstance(rows, Mapping):
            rows = [rows]
        extracted: list[str] = []
        for row in rows or []:
            if not isinstance(row, Mapping):
                continue
            content = row.get("memory") or row.get("text") or row.get("content")
            if isinstance(content, str) and content.strip():
                extracted.append(content.strip())
                if self.graph_backend is not None:
                    metadata = row.get("metadata") if isinstance(row.get("metadata"), Mapping) else {}
                    self.graph_backend.ingest_confirmed_memory(
                        Memory(
                            memory_id=str(row.get("id") or metadata.get("memory_id") or uuid4().hex),
                            memory_type=str(metadata.get("memory_type") or "fact"),
                            content=content.strip(),
                            created_at=str(row.get("created_at") or datetime.now(timezone.utc).isoformat()),
                            source=str(metadata.get("source") or "mem0"),
                            provenance="mem0:conversation",
                            inferred=True,
                        )
                    )
        return extracted

    def search(self, query: str, *, limit: int = 5) -> list[tuple[str, float]]:
        if not query.strip() or limit <= 0:
            return []
        response = self.client.search(
            query, top_k=limit, filters={"user_id": "sandy-primary"}
        )
        rows = response.get("results", response) if isinstance(response, Mapping) else response
        results: list[tuple[str, float]] = []
        for row in rows or []:
            if not isinstance(row, Mapping):
                continue
            metadata = row.get("metadata")
            memory_id = metadata.get("memory_id") if isinstance(metadata, Mapping) else row.get("memory_id")
            if not memory_id:
                continue
            try:
                score = float(row.get("score", 0.0))
            except (TypeError, ValueError):
                score = 0.0
            results.append((str(memory_id), score))
        return results[:limit]
