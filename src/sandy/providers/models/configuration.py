"""Model provider configuration (extends SandyConfig; no second config system)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from .errors import ModelConfigurationError

SUPPORTED_PROVIDERS = frozenset({"mock", "failing", "gemini", "ollama"})


@dataclass(frozen=True)
class ModelProviderConfig:
    """Provider-independent model settings loaded from SandyConfig / environment."""

    provider: str = "mock"
    model_name: str = ""
    temperature: float = 0.7
    max_tokens: int = 1024
    timeout_seconds: float = 30.0
    max_retries: int = 0
    ollama_base_url: str = "http://127.0.0.1:11434"

    def normalized_provider(self) -> str:
        return self.provider.strip().lower()

    def validate(self) -> None:
        provider = self.normalized_provider()
        if provider not in SUPPORTED_PROVIDERS:
            raise ModelConfigurationError(
                f"Unsupported MODEL_PROVIDER: {self.provider!r}. "
                f"Supported: {', '.join(sorted(SUPPORTED_PROVIDERS))}"
            )
        if self.timeout_seconds <= 0:
            raise ModelConfigurationError("MODEL_TIMEOUT must be > 0")
        if self.max_retries < 0:
            raise ModelConfigurationError("MODEL_MAX_RETRIES must be >= 0")
        if self.max_tokens <= 0:
            raise ModelConfigurationError("MODEL_MAX_TOKENS must be > 0")
        if provider == "ollama" and not (self.model_name or "").strip():
            raise ModelConfigurationError(
                "MODEL_NAME is required when MODEL_PROVIDER=ollama "
                "(example: gemma3:1b)"
            )
        if provider == "gemini" and not (self.model_name or "").strip():
            raise ModelConfigurationError(
                "MODEL_NAME is required when MODEL_PROVIDER=gemini"
            )


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def load_model_provider_config(
    *,
    provider: str | None = None,
    model_name: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    timeout_seconds: float | None = None,
    max_retries: int | None = None,
    ollama_base_url: str | None = None,
) -> ModelProviderConfig:
    """
    Resolve model settings from explicit args, then environment, then defaults.

    Credentials (GEMINI_API_KEY) are intentionally NOT stored on this object.
    """
    cfg = ModelProviderConfig(
        provider=(
            provider
            or _env("MODEL_PROVIDER", "mock")
            or "mock"
        ),
        model_name=(
            model_name
            if model_name is not None
            else (_env("MODEL_NAME", "") or "")
        ),
        temperature=float(
            temperature
            if temperature is not None
            else (_env("MODEL_TEMPERATURE", "0.7") or "0.7")
        ),
        max_tokens=int(
            max_tokens
            if max_tokens is not None
            else (_env("MODEL_MAX_TOKENS", "1024") or "1024")
        ),
        timeout_seconds=float(
            timeout_seconds
            if timeout_seconds is not None
            else (_env("MODEL_TIMEOUT", "30") or "30")
        ),
        max_retries=int(
            max_retries
            if max_retries is not None
            else (_env("MODEL_MAX_RETRIES", "0") or "0")
        ),
        ollama_base_url=(
            ollama_base_url
            or _env("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
            or "http://127.0.0.1:11434"
        ),
    )
    cfg.validate()
    return cfg


def gemini_api_key_from_env() -> str | None:
    """Read Gemini API key from environment only. Never log the return value."""
    return _env("GEMINI_API_KEY")
