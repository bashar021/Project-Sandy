"""Shared adapter helpers: timeout racing and safe retries."""

from __future__ import annotations

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from typing import TypeVar

from ..errors import (
    ModelAuthenticationError,
    ModelError,
    ModelInvalidResponseError,
    ModelRateLimitError,
    ModelTimeoutError,
)
from ..responses import ModelStatus

T = TypeVar("T")

_NON_RETRYABLE = (
    ModelAuthenticationError,
    ModelInvalidResponseError,
    ModelRateLimitError,
)


def run_with_timeout(fn: Callable[[], T], timeout_seconds: float) -> T:
    if timeout_seconds <= 0:
        raise ModelTimeoutError("timeout_seconds must be > 0")
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(fn)
        try:
            return future.result(timeout=timeout_seconds)
        except FuturesTimeout as exc:
            future.cancel()
            raise ModelTimeoutError(
                f"Model request exceeded timeout of {timeout_seconds}s"
            ) from exc


def call_with_retries(
    fn: Callable[[], T],
    *,
    max_retries: int,
    retryable: tuple[type[BaseException], ...] = (ModelError,),
) -> T:
    attempts = max(0, max_retries) + 1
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
    return ModelStatus.PROVIDER_ERROR
