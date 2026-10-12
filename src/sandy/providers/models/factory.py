"""Simple provider factory / resolution (no intelligent routing)."""

from __future__ import annotations

from typing import Any

from .configuration import (
    ModelProviderConfig,
    gemini_api_key_from_env,
    groq_api_key_from_env,
    load_model_provider_config,
)
from .errors import ModelAuthenticationError, ModelConfigurationError
from .failing import FailingModel
from .interface import ModelInterface
from .mock import MockModel
from .observability import ModelCallRecorder
from .providers.gemini import GeminiAdapter
from .providers.groq import GroqAdapter


def create_model_provider(
    config: ModelProviderConfig | None = None,
    *,
    recorder: ModelCallRecorder | None = None,
    gemini_generate_fn: Any | None = None,
    api_key: str | None = None,
) -> ModelInterface:
    """
    Resolve a ModelInterface from configuration.

    Does not implement routing, fallback, or multi-model orchestration.
    """
    cfg = config or load_model_provider_config()
    cfg.validate()
    provider = cfg.normalized_provider()

    if provider == "mock":
        return MockModel(model_name=cfg.model_name or "mock")
    if provider == "failing":
        return FailingModel()
    if provider == "gemini":
        key = api_key if api_key is not None else gemini_api_key_from_env()
        if not key:
            raise ModelAuthenticationError(
                "GEMINI_API_KEY is required for MODEL_PROVIDER=gemini",
                provider="gemini",
            )
        return GeminiAdapter(
            cfg,
            api_key=key,
            generate_fn=gemini_generate_fn,
            recorder=recorder,
        )
    if provider == "groq":
        key = api_key if api_key is not None else groq_api_key_from_env()
        if not key:
            raise ModelAuthenticationError(
                "GROQ_API_KEY is required for MODEL_PROVIDER=groq", provider="groq"
            )
        return GroqAdapter(cfg, api_key=key, recorder=recorder)
    raise ModelConfigurationError(f"Unsupported provider: {provider}")
