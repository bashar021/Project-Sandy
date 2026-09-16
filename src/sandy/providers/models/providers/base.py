"""Shared adapter helpers: caller-facing timeout and safe retries."""

from __future__ import annotations

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from typing import TypeVar

from ..configuration import ModelProviderConfig
from ..errors import (
    ModelAuthenticationError,
    ModelConfigurationError,
    ModelError,
    ModelInvalidResponseError,
    ModelRateLimitError,
    ModelTimeoutError,
)
from ..messages import ModelMessage
from ..responses import ModelStatus

T = TypeVar("T")

_NON_RETRYABLE = (
    ModelAuthenticationError,
    ModelInvalidResponseError,
    ModelRateLimitError,
    ModelConfigurationError,
)


def run_with_timeout(fn: Callable[[], T], timeout_seconds: float) -> T:
    """
    Enforce a caller-facing timeout without blocking on abandoned workers.

    Important: Python threads cannot forcibly kill arbitrary provider code.
    This helper returns/raises near ``timeout_seconds`` from the caller's
    perspective by shutting down the executor with ``wait=False``. The
    underlying operation may continue briefly in the background; adapters
    should also use native request timeouts where available.
    """
    if timeout_seconds <= 0:
        raise ModelTimeoutError("timeout_seconds must be > 0")

    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(fn)
    try:
        try:
            return future.result(timeout=timeout_seconds)
        except FuturesTimeout:
            # Do not wait for the slow worker — that would defeat the timeout.
            raise ModelTimeoutError(
                f"Model request exceeded timeout of {timeout_seconds}s"
            ) from None
    finally:
        # wait=False: caller-facing latency stays near the configured timeout.
        # cancel_futures=True (3.9+) drops queued work; running work is abandoned.
        executor.shutdown(wait=False, cancel_futures=True)


def call_with_retries(
    fn: Callable[[], T],
    *,
    max_retries: int,
    retryable: tuple[type[BaseException], ...] = (ModelError,),
) -> T:
    """
    Retry transient failures only.

    ``max_retries=0`` ⇒ exactly one attempt.
    ``max_retries=N`` ⇒ at most ``N + 1`` attempts.

    Never retries authentication, invalid response, rate-limit, or configuration errors.
    """
    if max_retries < 0:
        raise ModelConfigurationError("MODEL_MAX_RETRIES must be >= 0")
    attempts = max_retries + 1
    last_exc: BaseException | None = None
    for attempt in range(attempts):
        try:
            return fn()
        except _NON_RETRYABLE:
            raise
        except retryable as exc:
            last_exc = exc
            if attempt >= attempts - 1:
                raise
            time.sleep(0)
    assert last_exc is not None
    raise last_exc


def status_for_exception(exc: BaseException) -> ModelStatus:
    if isinstance(exc, ModelAuthenticationError):
        return ModelStatus.AUTHENTICATION_FAILURE
    if isinstance(exc, ModelRateLimitError):
        return ModelStatus.RATE_LIMITED
    if isinstance(exc, ModelTimeoutError):
        return ModelStatus.TIMEOUT
    if isinstance(exc, ModelInvalidResponseError):
        return ModelStatus.INVALID_RESPONSE
    if isinstance(exc, ModelConfigurationError):
        return ModelStatus.FAILURE
    return ModelStatus.PROVIDER_ERROR


def validate_generation_input(
    messages: list[ModelMessage],
    config: ModelProviderConfig,
    *,
    provider: str,
    require_messages: bool = True,
) -> None:
    """Shared pre-request validation for real providers (not mock/failing)."""
    config.validate()
    if require_messages and not messages:
        raise ModelInvalidResponseError(
            "Message list must be non-empty for model generation",
            provider=provider,
        )
    if not (config.model_name or "").strip():
        raise ModelConfigurationError(
            f"MODEL_NAME is required for provider={provider}"
        )
    if config.timeout_seconds <= 0:
        raise ModelConfigurationError("MODEL_TIMEOUT must be > 0")
    if config.max_tokens <= 0:
        raise ModelConfigurationError("MODEL_MAX_TOKENS must be > 0")
    if config.max_retries < 0:
        raise ModelConfigurationError("MODEL_MAX_RETRIES must be >= 0")
