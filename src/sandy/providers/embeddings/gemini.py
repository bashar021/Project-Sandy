"""Gemini embedding adapter.

This adapter returns vectors only. It never writes memory, grants authority,
or decides what Sandy should believe.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from src.sandy.providers.models.configuration import gemini_api_key_from_env


def _default_embed(text: str, *, model: str, api_key: str) -> list[float]:
    try:
        from google import genai
    except ImportError as exc:
        raise RuntimeError(
            "google-genai package is required for Gemini embeddings"
        ) from exc
    client = genai.Client(api_key=api_key)
    response = client.models.embed_content(model=model, contents=text)
    embeddings = getattr(response, "embeddings", None) or []
    if not embeddings:
        raise RuntimeError("Gemini returned no embedding")
    values = getattr(embeddings[0], "values", None)
    if not values:
        raise RuntimeError("Gemini returned an empty embedding")
    return [float(value) for value in values]


class GeminiEmbeddingProvider:
    """Provider-neutral Gemini embedding boundary with injectable test calls."""

    provider_name = "gemini"

    def __init__(
        self,
        *,
        model: str = "gemini-embedding-001",
        api_key: str | None = None,
        embed_fn: Callable[[str, str, str], Sequence[float]] | None = None,
    ) -> None:
        self.model = model
        self.api_key = api_key if api_key is not None else gemini_api_key_from_env()
        self._embed_fn = embed_fn

    def embed(self, text: str) -> list[float]:
        if not isinstance(text, str) or not text.strip():
            return []
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is required for Gemini embeddings")
        if self._embed_fn is not None:
            values = self._embed_fn(text, self.model, self.api_key)
        else:
            values = _default_embed(text, model=self.model, api_key=self.api_key)
        return [float(value) for value in values]
