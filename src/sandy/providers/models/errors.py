"""Normalized model error hierarchy (provider SDK exceptions stop at adapters)."""

from __future__ import annotations


class ModelError(Exception):
    """Base model-layer error. Safe for cognition to observe."""

    def __init__(self, message: str, *, provider: str | None = None) -> None:
        super().__init__(message)
        self.provider = provider


class ModelTimeoutError(ModelError):
    """Provider call exceeded configured timeout."""


class ModelAuthenticationError(ModelError):
    """Missing/invalid credentials or auth rejection."""


class ModelRateLimitError(ModelError):
    """Provider rate limit / quota exceeded."""


class ModelProviderError(ModelError):
    """Generic provider failure (connection, 5xx, unavailable, etc.)."""


class ModelInvalidResponseError(ModelError):
    """Provider returned a malformed or empty response."""


class ModelConfigurationError(ModelError):
    """Invalid or incomplete model configuration."""
