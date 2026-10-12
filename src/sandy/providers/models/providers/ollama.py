"""Ollama provider adapter. Ollama HTTP details stay inside this module."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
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
from ..sanitization import safe_exception_diagnostic, sanitize_error_message
from ..streaming import (
    ModelStreamEvent,
    StreamCancelled,
    StreamError,
    parse_ndjson_stream,
)
from .base import (
    call_with_retries,
    run_with_timeout,
    status_for_exception,
    validate_generation_input,
)

if TYPE_CHECKING:
    from src.sandy.self.personality.personality import InteractionContext

HttpPostFn = Callable[[str, dict[str, Any], float], dict[str, Any]]
HttpStreamFn = Callable[[str, dict[str, Any], float], Iterator[bytes]]


def _streaming_enabled() -> bool:
    """Return True only when SANDY_OLLAMA_STREAMING=1 is set in the environment."""
    return os.environ.get("SANDY_OLLAMA_STREAMING", "").strip() == "1"


def _messages_to_ollama(messages: list[ModelMessage]) -> list[dict[str, str]]:
    mapped: list[dict[str, str]] = []
    for message in messages:
        if message.role == ModelRole.TOOL:
            role = "user"
        else:
            role = message.role.value
        mapped.append({"role": role, "content": message.content})
    return mapped


def _default_ollama_stream(
    url: str, payload: dict[str, Any], timeout_seconds: float
) -> Iterator[bytes]:
    """Open an Ollama streaming request and yield raw bytes chunk by chunk.

    The native socket timeout acts as an approximate idle-timeout guard; the
    parser's ``idle_timeout_seconds`` enforces the precise limit.
    """
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        response = urllib.request.urlopen(request, timeout=timeout_seconds)
    except urllib.error.HTTPError as exc:
        detail = sanitize_error_message(
            exc.read().decode("utf-8", errors="replace")
        )
        raise ModelProviderError(
            f"Ollama HTTP {exc.code}: {detail}", provider="ollama"
        ) from None
    except urllib.error.URLError as exc:
        reason = sanitize_error_message(str(getattr(exc, "reason", exc)))
        raise ModelProviderError(
            f"Ollama connection failed: {reason}", provider="ollama"
        ) from None
    except TimeoutError:
        raise ModelTimeoutError(
            "Ollama streaming request timed out", provider="ollama"
        ) from None
    except Exception as exc:  # noqa: BLE001
        raise ModelProviderError(
            safe_exception_diagnostic(exc, provider="ollama"),
            provider="ollama",
        ) from None

    try:
        while True:
            chunk = response.read(4096)
            if not chunk:
                break
            yield chunk
    finally:
        response.close()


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
        # Native network timeout — primary termination for HTTP I/O.
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = sanitize_error_message(
            exc.read().decode("utf-8", errors="replace")
        )
        raise ModelProviderError(
            f"Ollama HTTP {exc.code}: {detail}", provider="ollama"
        ) from None
    except urllib.error.URLError as exc:
        reason = sanitize_error_message(str(getattr(exc, "reason", exc)))
        raise ModelProviderError(
            f"Ollama connection failed: {reason}", provider="ollama"
        ) from None
    except TimeoutError:
        raise ModelTimeoutError(
            "Ollama request timed out", provider="ollama"
        ) from None
    except Exception as exc:  # noqa: BLE001
        raise ModelProviderError(
            safe_exception_diagnostic(exc, provider="ollama"),
            provider="ollama",
        ) from None
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        raise ModelInvalidResponseError(
            "Ollama returned non-JSON response", provider="ollama"
        ) from None


class OllamaAdapter:
    """Ollama adapter implementing ModelInterface (default model: gemma3:1b)."""

    provider_name = "ollama"

    def __init__(
        self,
        config: ModelProviderConfig,
        *,
        http_post: HttpPostFn | None = None,
        http_stream: HttpStreamFn | None = None,
        recorder: ModelCallRecorder | None = None,
    ) -> None:
        self.config = config
        self.model_name = config.model_name or "gemma3:1b"
        self._http_post = http_post or _default_ollama_post
        self._http_stream: HttpStreamFn = http_stream or _default_ollama_stream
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
            payload = {
                "model": self.model_name,
                "messages": _messages_to_ollama(messages),
                "stream": False,
                "options": {
                    "temperature": self.config.temperature,
                    "num_predict": self.config.max_tokens,
                },
            }
            # Native HTTP timeout is the primary bound; caller-facing race below
            # ensures the public generate() returns near timeout_seconds.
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

    def generate_stream(
        self,
        messages: list[ModelMessage],
        interaction_context: "InteractionContext | None" = None,
        cancellation: object | None = None,
    ) -> Iterator[ModelStreamEvent]:
        """Yield ``ModelStreamEvent`` objects from an Ollama streaming response.

        Feature-gated: raises ``RuntimeError`` unless the environment variable
        ``SANDY_OLLAMA_STREAMING=1`` is set.  When the flag is absent the
        ``generate()`` path is 100% unchanged.

        This method:
        1. Submits to Ollama's ``/api/chat`` with ``"stream": True``.
        2. Parses the NDJSON response line by line via ``parse_ndjson_stream``.
        3. Yields ``ModelStreamEvent`` objects (delta then terminal).
        4. Enforces all §6.4 bounds (size, timeouts, protocol).
        5. Emits NO provisional CLI text, speech, partial assistant
           persistence, tool operations, memory updates, or Agency actions.

        The caller is responsible for:
        * Concatenating ``event.delta`` values to reconstruct full text.
        * Calling the existing normalisation/final validation path after a
          successful terminal event.
        * Not persisting anything if a ``StreamError`` is raised.

        Parameters
        ----------
        messages:
            Short-term context messages, same contract as ``generate()``.
        interaction_context:
            Accepted but not used (mirrors ``generate()`` signature).
        cancellation:
            Accepted but not used directly; pass ``cancellation_check``
            kwarg to ``parse_ndjson_stream`` for granular cancellation.
        """
        if not _streaming_enabled():
            raise RuntimeError(
                "OllamaAdapter.generate_stream() is disabled. "
                "Set SANDY_OLLAMA_STREAMING=1 to enable the streaming transport."
            )

        _ = interaction_context
        _ = cancellation

        validate_generation_input(messages, self.config, provider=self.provider_name)

        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": _messages_to_ollama(messages),
            "stream": True,
            "options": {
                "temperature": self.config.temperature,
                "num_predict": self.config.max_tokens,
            },
        }

        byte_source = self._http_stream(
            self._chat_url, payload, self.config.timeout_seconds
        )

        yield from parse_ndjson_stream(
            byte_source,
            idle_timeout_seconds=self.config.timeout_seconds,
            total_deadline_seconds=self.config.timeout_seconds * 10,
        )
