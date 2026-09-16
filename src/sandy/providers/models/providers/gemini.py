"""Gemini provider adapter. Gemini SDK types stay inside this module."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ..configuration import ModelProviderConfig, gemini_api_key_from_env
from ..errors import (
    ModelAuthenticationError,
    ModelError,
    ModelInvalidResponseError,
    ModelProviderError,
    ModelRateLimitError,
    ModelTimeoutError,
)
from ..messages import ModelMessage, ModelRole
from ..observability import ModelCallRecorder, stamp_completed
from ..responses import ModelResponse, ModelStatus, ModelUsage
from ..sanitization import safe_exception_diagnostic, sanitize_error_message
from .base import (
    call_with_retries,
    run_with_timeout,
    status_for_exception,
    validate_generation_input,
)

if TYPE_CHECKING:
    from src.sandy.self.personality.personality import InteractionContext

GenerateFn = Callable[[list[dict[str, Any]], dict[str, Any]], dict[str, Any]]


def _messages_to_gemini_contents(messages: list[ModelMessage]) -> list[dict[str, Any]]:
    contents: list[dict[str, Any]] = []
    for message in messages:
        if message.role == ModelRole.SYSTEM:
            # Gemini system instruction is handled separately when present.
            continue
        role = "user" if message.role in {ModelRole.USER, ModelRole.TOOL} else "model"
        contents.append({"role": role, "parts": [{"text": message.content}]})
    return contents


def _system_instruction(messages: list[ModelMessage]) -> str | None:
    parts = [m.content for m in messages if m.role == ModelRole.SYSTEM]
    if not parts:
        return None
    return "\n\n".join(parts)


def _default_gemini_generate(
    contents: list[dict[str, Any]],
    options: dict[str, Any],
) -> dict[str, Any]:
    api_key = options.get("api_key")
    if not api_key:
        raise ModelAuthenticationError(
            "GEMINI_API_KEY is missing", provider="gemini"
        )
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise ModelProviderError(
            "google-genai package is required for Gemini provider",
            provider="gemini",
        ) from exc

    timeout_seconds = float(options.get("timeout_seconds") or 30.0)
    # google-genai HttpOptions.timeout is in milliseconds.
    http_options = types.HttpOptions(timeout=int(timeout_seconds * 1000))
    client = genai.Client(api_key=api_key, http_options=http_options)
    config_kwargs: dict[str, Any] = {
        "temperature": options.get("temperature"),
        "max_output_tokens": options.get("max_tokens"),
    }
    system = options.get("system_instruction")
    if system:
        config_kwargs["system_instruction"] = system
    # Drop Nones
    config_kwargs = {k: v for k, v in config_kwargs.items() if v is not None}
    try:
        response = client.models.generate_content(
            model=options["model_name"],
            contents=contents,
            config=types.GenerateContentConfig(**config_kwargs)
            if config_kwargs
            else None,
        )
    except Exception as exc:  # noqa: BLE001 — translate at boundary
        raise _translate_gemini_exception(exc) from None

    text = getattr(response, "text", None)
    if not text:
        # Fallback extract
        try:
            text = response.candidates[0].content.parts[0].text  # type: ignore[index]
        except Exception:  # noqa: BLE001
            raise ModelInvalidResponseError(
                "Gemini returned no text content", provider="gemini"
            ) from None
    usage_meta = getattr(response, "usage_metadata", None)
    usage = None
    if usage_meta is not None:
        usage = {
            "input_tokens": getattr(usage_meta, "prompt_token_count", None),
            "output_tokens": getattr(usage_meta, "candidates_token_count", None),
            "total_tokens": getattr(usage_meta, "total_token_count", None),
        }
    finish = None
    try:
        finish = str(response.candidates[0].finish_reason)  # type: ignore[index]
    except Exception:  # noqa: BLE001
        finish = None
    return {"text": text, "usage": usage, "finish_reason": finish}


def _translate_gemini_exception(exc: Exception) -> ModelError:
    """Map Gemini SDK exceptions to normalized errors without leaking secrets."""
    name = type(exc).__name__.lower()
    # Sanitize before classification so secret material never enters ModelError.
    message = sanitize_error_message(str(exc))
    diagnostic = safe_exception_diagnostic(exc, provider="gemini")
    lowered = message.lower()
    if "api key" in lowered or "unauthenticated" in lowered or "401" in lowered:
        return ModelAuthenticationError(diagnostic, provider="gemini")
    if "429" in lowered or "rate" in lowered or "quota" in lowered:
        return ModelRateLimitError(diagnostic, provider="gemini")
    if "timeout" in lowered or "timed out" in lowered:
        return ModelTimeoutError(diagnostic, provider="gemini")
    if "invalid" in name or "parse" in lowered:
        return ModelInvalidResponseError(diagnostic, provider="gemini")
    return ModelProviderError(diagnostic, provider="gemini")


class GeminiAdapter:
    """Gemini adapter implementing ModelInterface."""

    provider_name = "gemini"

    def __init__(
        self,
        config: ModelProviderConfig,
        *,
        api_key: str | None = None,
        generate_fn: GenerateFn | None = None,
        recorder: ModelCallRecorder | None = None,
    ) -> None:
        self.config = config
        self._api_key = api_key if api_key is not None else gemini_api_key_from_env()
        self._generate_fn = generate_fn or _default_gemini_generate
        self.recorder = recorder
        self.model_name = config.model_name

    def generate(
        self,
        messages: list[ModelMessage],
        interaction_context: InteractionContext | None = None,
    ) -> ModelResponse:
        _ = interaction_context  # presentation context; not Gemini-specific config
        started = time.monotonic()
        request_meta = {"message_count": len(messages)}

        try:
            validate_generation_input(
                messages, self.config, provider=self.provider_name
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

        def _call() -> dict[str, Any]:
            contents = _messages_to_gemini_contents(messages)
            if not contents:
                raise ModelInvalidResponseError(
                    "No user/assistant messages to send to Gemini",
                    provider="gemini",
                )
            options = {
                "api_key": self._api_key,
                "model_name": self.config.model_name,
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
                "timeout_seconds": self.config.timeout_seconds,
                "system_instruction": _system_instruction(messages),
            }
            return self._generate_fn(contents, options)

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

        text = str(raw.get("text") or "").strip()
        if not text:
            err = ModelInvalidResponseError(
                "Gemini returned empty content", provider="gemini"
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

        usage_raw = raw.get("usage") or {}
        usage = ModelUsage(
            input_tokens=usage_raw.get("input_tokens"),
            output_tokens=usage_raw.get("output_tokens"),
            total_tokens=usage_raw.get("total_tokens"),
        )
        latency = round((time.monotonic() - started) * 1000.0, 3)
        response = ModelResponse(
            content=text,
            status=ModelStatus.SUCCESS,
            finish_reason=raw.get("finish_reason"),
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
