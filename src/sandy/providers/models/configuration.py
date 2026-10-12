"""Model provider configuration (normalized provider-layer value object).

Authoritative application configuration lives on ``SandyConfig``.
``ModelProviderConfig`` is derived from it — it is not a second env parser.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .errors import ModelConfigurationError

if TYPE_CHECKING:
    from src.sandy.core.configuration.config import SandyConfig

SUPPORTED_PROVIDERS = frozenset({"mock", "failing", "gemini", "groq"})


@dataclass(frozen=True)
class ModelProviderConfig:
    """Provider-layer normalized model settings (not an independent config system)."""

    provider: str = "mock"
    model_name: str = ""
    temperature: float = 0.7
    max_tokens: int = 1024
    timeout_seconds: float = 30.0
    max_retries: int = 0
    groq_base_url: str = "https://api.groq.com/openai/v1"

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
        if provider == "gemini" and not (self.model_name or "").strip():
            raise ModelConfigurationError(
                "MODEL_NAME is required when MODEL_PROVIDER=gemini"
            )
        if provider == "groq" and not (self.model_name or "").strip():
            raise ModelConfigurationError(
                "MODEL_NAME is required when MODEL_PROVIDER=groq"
            )


def model_provider_config_from_sandy(config: SandyConfig) -> ModelProviderConfig:
    """
    Convert authoritative ``SandyConfig`` → provider-layer ``ModelProviderConfig``.

    Credentials are never copied; ``GEMINI_API_KEY`` stays environment-only.
    """
    cfg = ModelProviderConfig(
        provider=config.model_provider,
        model_name=config.model_name,
        temperature=config.model_temperature,
        max_tokens=config.model_max_tokens,
        timeout_seconds=config.model_timeout,
        max_retries=config.model_max_retries,
        groq_base_url=config.groq_base_url,
    )
    cfg.validate()
    return cfg


def load_model_provider_config(
    *,
    provider: str | None = None,
    model_name: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    timeout_seconds: float | None = None,
    max_retries: int | None = None,
    groq_base_url: str | None = None,
    sandy_config: SandyConfig | None = None,
) -> ModelProviderConfig:
    """
    Resolve ``ModelProviderConfig`` from ``SandyConfig`` with optional overlays.

    Environment variables are interpreted only by ``get_config()`` / ``SandyConfig``.
    This function does not re-parse the environment independently.
    """
    from src.sandy.core.configuration.config import get_config

    base = sandy_config if sandy_config is not None else get_config()
    cfg = ModelProviderConfig(
        provider=provider if provider is not None else base.model_provider,
        model_name=model_name if model_name is not None else base.model_name,
        temperature=(
            temperature if temperature is not None else base.model_temperature
        ),
        max_tokens=max_tokens if max_tokens is not None else base.model_max_tokens,
        timeout_seconds=(
            timeout_seconds if timeout_seconds is not None else base.model_timeout
        ),
        max_retries=(
            max_retries if max_retries is not None else base.model_max_retries
        ),
        groq_base_url=(
            groq_base_url if groq_base_url is not None else base.groq_base_url
        ),
    )
    cfg.validate()
    return cfg


def gemini_api_key_from_env() -> str | None:
    """Read Gemini API key from environment only. Never log the return value."""
    value = os.environ.get("GEMINI_API_KEY")
    if value is None or not str(value).strip():
        return None
    return str(value).strip()


def groq_api_key_from_env() -> str | None:
    """Read the Groq API key from env; accept GRQ_API_KEY as a typo alias."""
    import os
    for name in ("GROQ_API_KEY", "GRQ_API_KEY"):
        value = os.environ.get(name)
        if value is not None and str(value).strip():
            return str(value).strip()
    return None
