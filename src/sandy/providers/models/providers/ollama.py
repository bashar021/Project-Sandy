"""Ollama provider adapter. Ollama HTTP details stay inside this module."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ..configuration import ModelProviderConfig
from ..errors import (
    ModelInvalidResponseError,
    ModelProviderError,
    ModelTimeoutError,
)
from ..messages import ModelMessage, ModelRole
from ..observability import ModelCallRecorder, stamp_completed
from ..responses import ModelResponse, ModelStatus, ModelUsage
from .base import call_with_retries, run_with_timeout, status_for_exception

if TYPE_CHECKING:
    from src.sandy.self.personality.personality import InteractionContext

HttpPostFn = Callable[[str, dict[str, Any], float], dict[str, Any]]


def _messages_to_ollama(messages: list[ModelMessage]) -> list[dict[str, str]]:
    mapped: list[dict[str, str]] = []
    for message in messages:
        if message.role == ModelRole.TOOL:
            role = "user"
        else:
            role = message.role.value
        mapped.append({"role": role, "content": message.content})
    return mapped


def _default_ollama_post(
    url: str, payload: dict[str, Any], timeout_seconds: float
) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise ModelProviderError(
            f"Ollama HTTP {exc.code}: {detail}", provider="ollama"
        ) from exc
    except urllib.error.URLError as exc:
        raise ModelProviderError(
            f"Ollama connection failed: {exc.reason}", provider="ollama"
        ) from exc
    except TimeoutError as exc:
        raise ModelTimeoutError(
            "Ollama request timed out", provider="ollama"
        ) from exc
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise ModelInvalidResponseError(
            "Ollama returned non-JSON response", provider="ollama"
        ) from exc


class OllamaAdapter:
    """Ollama adapter implementing ModelInterface (default model: gemma3:1b)."""

    provider_name = "ollama"

    def __init__(
        self,
        config: ModelProviderConfig,
        *,
        http_post: HttpPostFn | None = None,
        recorder: ModelCallRecorder | None = None,
    ) -> None:
        self.config = config
        self.model_name = config.model_name or "gemma3:1b"
        self._http_post = http_post or _default_ollama_post
        self.recorder = recorder
        base = config.ollama_base_url.rstrip("/")
        self._chat_url = f"{base}/api/chat"

    def generate(
        self,
        messages: list[ModelMessage],
        interaction_context: InteractionContext | None = None,
    ) -> ModelResponse:
        _ = interaction_context
        started = time.monotonic()
        request_meta = {"message_count": len(messages)}

        def _call() -> dict[str, Any]:
            payload = {
                "model": self.model_name,
                "messages": _messages_to_ollama(messages),
                "stream": False,
                "options": {
                    "temperature": self.config.temperature,
                    "num_predict": self.config.max_tokens,
                },
            }
            return self._http_post(
                self._chat_url, payload, self.config.timeout_seconds
            )

        try:
            raw = call_with_retries(
                lambda: run_with_timeout(_call, self.config.timeout_seconds),
                max_retries=self.config.max_retries,
                retryable=(ModelProviderError, ModelTimeoutError),
            )
        except Exception as exc:
            if self.recorder is not None:
                self.recorder.record(
                    stamp_completed(
                        provider=self.provider_name,
                        model=self.model_name,
                        status=status_for_exception(exc),
                        started_monotonic=started,
                        error_type=type(exc).__name__,
                        metadata=request_meta,
                    )
                )
            raise

        message = raw.get("message") if isinstance(raw, dict) else None
        text = ""
        if isinstance(message, dict):
            text = str(message.get("content") or "").strip()
        if not text:
            err = ModelInvalidResponseError(
                "Ollama returned empty content", provider="ollama"
            )
            if self.recorder is not None:
                self.recorder.record(
                    stamp_completed(
                        provider=self.provider_name,
                        model=self.model_name,
                        status=ModelStatus.INVALID_RESPONSE,
                        started_monotonic=started,
                        error_type=type(err).__name__,
                        metadata=request_meta,
                    )
                )
            raise err

        usage = ModelUsage(
            input_tokens=raw.get("prompt_eval_count"),
            output_tokens=raw.get("eval_count"),
            total_tokens=(
                (raw.get("prompt_eval_count") or 0) + (raw.get("eval_count") or 0)
                if raw.get("prompt_eval_count") is not None
                or raw.get("eval_count") is not None
                else None
            ),
        )
        latency = round((time.monotonic() - started) * 1000.0, 3)
        response = ModelResponse(
            content=text,
            status=ModelStatus.SUCCESS,
            finish_reason=str(raw.get("done_reason") or "stop"),
            usage=usage,
            provider=self.provider_name,
            model=self.model_name,
            metadata={"message_count": len(messages)},
            latency_ms=latency,
        )
        if self.recorder is not None:
            self.recorder.record(
                stamp_completed(
                    provider=self.provider_name,
                    model=self.model_name,
                    status=ModelStatus.SUCCESS,
                    started_monotonic=started,
                    usage=usage.to_dict(),
                    finish_reason=response.finish_reason,
                    metadata=request_meta,
                )
            )
        return response
