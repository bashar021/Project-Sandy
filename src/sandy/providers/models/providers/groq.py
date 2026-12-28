"""Groq OpenAI-compatible model adapter."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

from ..configuration import ModelProviderConfig, groq_api_key_from_env
from ..errors import ModelAuthenticationError, ModelInvalidResponseError, ModelProviderError
from ..messages import ModelMessage
from ..observability import ModelCallRecorder, stamp_completed
from ..responses import ModelResponse, ModelStatus, ModelUsage
from ..sanitization import safe_exception_diagnostic, sanitize_error_message
from .base import call_with_retries, run_with_timeout, status_for_exception, validate_generation_input


def _default_groq_generate(url: str, payload: dict[str, Any], api_key: str, timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            # Groq's edge layer can reject Python's default
            # ``Python-urllib/...`` identity with HTTP 403/code 1010.
            # Use a stable application identity instead of impersonating a
            # browser or relying on a client-specific default.
            "User-Agent": "Sandy/0.1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = sanitize_error_message(exc.read().decode("utf-8", errors="replace"))
        if exc.code in {401, 403}:
            raise ModelAuthenticationError(f"Groq authentication failed: {detail}", provider="groq") from None
        raise ModelProviderError(f"Groq HTTP {exc.code}: {detail}", provider="groq") from None
    except Exception as exc:
        raise ModelProviderError(safe_exception_diagnostic(exc, provider="groq"), provider="groq") from None


class GroqAdapter:
    provider_name = "groq"

    def __init__(self, config: ModelProviderConfig, *, api_key: str | None = None, generate_fn=None, recorder: ModelCallRecorder | None = None) -> None:
        self.config = config
        self.model_name = config.model_name
        self._api_key = api_key if api_key is not None else groq_api_key_from_env()
        self._generate_fn = generate_fn
        self.recorder = recorder

    def generate(self, messages: list[ModelMessage], interaction_context: object = None) -> ModelResponse:
        _ = interaction_context
        validate_generation_input(messages, self.config, provider=self.provider_name)
        if not self._api_key:
            raise ModelAuthenticationError("GROQ_API_KEY is required for MODEL_PROVIDER=groq", provider="groq")
        started = time.monotonic()
        payload = {
            "model": self.model_name,
            "messages": [{"role": m.role.value, "content": m.content} for m in messages],
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "stream": False,
        }
        call = self._generate_fn or (lambda body: _default_groq_generate(
            f"{self.config.groq_base_url.rstrip('/')}/chat/completions", body, self._api_key or "", self.config.timeout_seconds
        ))
        try:
            raw = call_with_retries(
                lambda: run_with_timeout(
                    lambda: call(payload), self.config.timeout_seconds
                ),
                max_retries=self.config.max_retries,
                retryable=(ModelProviderError,),
            )
            choices = raw.get("choices") if isinstance(raw, dict) else None
            message = choices[0].get("message") if choices else None
            text = str(message.get("content") or "").strip() if isinstance(message, dict) else ""
            if not text:
                raise ModelInvalidResponseError("Groq returned empty content", provider="groq")
            usage = raw.get("usage") if isinstance(raw, dict) and isinstance(raw.get("usage"), dict) else None
            return ModelResponse(
                content=text, provider=self.provider_name, model=self.model_name,
                finish_reason=str(choices[0].get("finish_reason")) if choices and choices[0].get("finish_reason") else None,
                usage=ModelUsage(
                    input_tokens=usage.get("prompt_tokens") if usage else None,
                    output_tokens=usage.get("completion_tokens") if usage else None,
                    total_tokens=usage.get("total_tokens") if usage else None,
                ),
            )
        except Exception as exc:
            if self.recorder is not None:
                self.recorder.record(stamp_completed(provider="groq", model=self.model_name, status=status_for_exception(exc), started_monotonic=started, error_type=type(exc).__name__, metadata={"message_count": len(messages)}))
            raise
