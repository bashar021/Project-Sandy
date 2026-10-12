"""Mem0 adapter behind Sandy's authoritative memory boundary."""

from __future__ import annotations

from collections.abc import Mapping
import os
from pathlib import Path
from typing import Any

from src.sandy.cognition.memory.memory import (
    MEMORY_SENSITIVITY_NORMAL,
    Memory,
)


class Mem0DerivedMemoryIndex:
    """Rebuildable Mem0 index; it is never the source of memory truth.

    ``client`` is injectable so repository tests never need the optional Mem0
    package or a live provider. The default client is created lazily and uses a
    local Qdrant path when Mem0 is installed.
    """

    provider_name = "mem0"

    def __init__(
        self,
        *,
        data_dir: Path,
        llm_model: str,
        embedding_model: str,
        groq_api_key: str | None = None,
        gemini_api_key: str | None = None,
        client: Any | None = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.llm_model = llm_model
        self.embedding_model = embedding_model
        self.groq_api_key = groq_api_key
        self.gemini_api_key = gemini_api_key
        self._client = client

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
            if not self.groq_api_key or not self.gemini_api_key:
                raise RuntimeError(
                    "GROQ_API_KEY and GEMINI_API_KEY are required for Mem0"
                )
            config = {
                "llm": {
                    "provider": "groq",
                    "config": {
                        "model": self.llm_model,
                        "api_key": self.groq_api_key,
                    },
                },
                "embedder": {
                    "provider": "gemini",
                    "config": {
                        "model": self.embedding_model,
                        "api_key": self.gemini_api_key,
                    },
                },
                "vector_store": {
                    "provider": "qdrant",
                    "config": {
                        "path": str(self.data_dir / "mem0-index"),
                        "collection_name": "sandy_memories",
                    },
                },
            }
            self._client = Memory.from_config(config)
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
        if not self.groq_api_key or not self.gemini_api_key:
            raise RuntimeError(
                "GROQ_API_KEY and GEMINI_API_KEY are required for Mem0"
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
