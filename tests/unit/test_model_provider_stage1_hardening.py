"""Phase 2 Stage 1 gap closure / hardening tests (deterministic)."""

from __future__ import annotations

import ast
import inspect
import time
from pathlib import Path
from typing import Any

import pytest

from src.sandy.core.configuration.config import (
    ConfigurationError,
    SandyConfig,
    get_config,
)
from src.sandy.core.kernel.kernel import create_kernel
from src.sandy.cognition.context import ConversationService
from src.sandy.cognition.orchestration import IntelligenceOrchestrator
from src.sandy.providers.models import (
    FailingModel,
    GeminiAdapter,
    ModelAuthenticationError,
    ModelCallRecorder,
    ModelConfigurationError,
    ModelInvalidResponseError,
    ModelMessage,
    ModelProviderConfig,
    ModelProviderError,
    ModelRateLimitError,
    ModelResponse,
    ModelStatus,
    ModelTimeoutError,
    MockModel,
    OllamaAdapter,
    create_model_provider,
    load_model_provider_config,
    model_provider_config_from_sandy,
)
from src.sandy.providers.models.providers.base import call_with_retries, run_with_timeout
from src.sandy.providers.models.providers import gemini as gemini_mod
from src.sandy.providers.models.sanitization import (
    sanitize_error_message,
    sanitize_metadata,
)


# ---------------------------------------------------------------------------
# Gap A — configuration authority
# ---------------------------------------------------------------------------


def test_sandy_config_is_authority_for_model_provider_config():
    sandy = SandyConfig(
        model_provider="ollama",
        model_name="gemma3:1b",
        model_temperature=0.2,
        model_max_tokens=256,
        model_timeout=12.5,
        model_max_retries=2,
        ollama_base_url="http://127.0.0.1:11434",
    )
    cfg = model_provider_config_from_sandy(sandy)
    assert cfg.provider == "ollama"
    assert cfg.model_name == "gemma3:1b"
    assert cfg.temperature == 0.2
    assert cfg.max_tokens == 256
    assert cfg.timeout_seconds == 12.5
    assert cfg.max_retries == 2


def test_load_model_provider_config_uses_sandy_config_not_independent_env(
    monkeypatch: pytest.MonkeyPatch,
):
    # Env is interpreted only via get_config / SandyConfig.
    monkeypatch.setenv("MODEL_PROVIDER", "mock")
    monkeypatch.setenv("MODEL_NAME", "from-env")
    sandy = get_config()
    assert sandy.model_provider == "mock"
    assert sandy.model_name == "from-env"
    cfg = load_model_provider_config(sandy_config=sandy, provider="failing")
    assert cfg.provider == "failing"
    assert cfg.model_name == "from-env"


def test_sandy_data_dir_can_be_isolated_for_acceptance(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    isolated = tmp_path / "acceptance-data"
    monkeypatch.setenv("SANDY_DATA_DIR", str(isolated))
    config = get_config()
    assert config.data_dir == isolated


def test_model_provider_config_direct_construction_still_works():
    cfg = ModelProviderConfig(provider="mock", model_name="x")
    assert create_model_provider(cfg).generate(
        [ModelMessage(role="user", content="hi")]
    ).provider == "mock"


# ---------------------------------------------------------------------------
# Gap B — environment validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name,value",
    [
        ("MODEL_TEMPERATURE", "hello"),
        ("MODEL_MAX_TOKENS", "hello"),
        ("MODEL_TIMEOUT", "nope"),
        ("MODEL_MAX_RETRIES", "abc"),
    ],
)
def test_malformed_model_env_raises_configuration_error(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
):
    for key in (
        "MODEL_PROVIDER",
        "MODEL_NAME",
        "MODEL_TEMPERATURE",
        "MODEL_MAX_TOKENS",
        "MODEL_TIMEOUT",
        "MODEL_MAX_RETRIES",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv(name, value)
    with pytest.raises(ConfigurationError) as exc_info:
        get_config()
    assert name in str(exc_info.value)
    assert exc_info.value.field == name
    # No secret leakage from config errors
    assert "GEMINI" not in str(exc_info.value).upper() or "API_KEY" not in str(
        exc_info.value
    )


# ---------------------------------------------------------------------------
# Gap C — timeout semantics (caller-facing)
# ---------------------------------------------------------------------------


def test_caller_facing_timeout_does_not_wait_for_slow_worker():
    delay = 0.8
    timeout = 0.05

    def slow() -> str:
        time.sleep(delay)
        return "done"

    started = time.monotonic()
    with pytest.raises(ModelTimeoutError):
        run_with_timeout(slow, timeout)
    elapsed = time.monotonic() - started
    # Must return near the configured timeout, not after the full delay.
    assert elapsed < delay * 0.6
    assert elapsed < timeout + 0.35  # CI/macOS tolerance


def test_adapter_timeout_records_timeout_status_and_normalized_error():
    cfg = ModelProviderConfig(
        provider="gemini", model_name="gemini-test", timeout_seconds=0.05, max_retries=0
    )
    recorder = ModelCallRecorder()

    def slow_generate(contents, options):
        time.sleep(0.5)
        return {"text": "late"}

    adapter = GeminiAdapter(
        cfg, api_key="x", generate_fn=slow_generate, recorder=recorder
    )
    started = time.monotonic()
    with pytest.raises(ModelTimeoutError):
        adapter.generate([ModelMessage(role="user", content="hi")])
    elapsed = time.monotonic() - started
    assert elapsed < 0.45
    records = recorder.list_records()
    assert records
    assert records[0].status == ModelStatus.TIMEOUT.value
    assert records[0].error_type == "ModelTimeoutError"


# ---------------------------------------------------------------------------
# Gap D / E — sanitization + observability privacy
# ---------------------------------------------------------------------------


def test_sanitize_error_message_redacts_secrets():
    raw = (
        "Auth failed api_key=test-secret-api-key "
        "Authorization: Bearer test-token "
        "Bearer test-token more"
    )
    cleaned = sanitize_error_message(raw)
    assert "test-secret-api-key" not in cleaned
    assert "test-token" not in cleaned
    assert "Bearer test-token" not in cleaned
    assert "[REDACTED]" in cleaned


def test_gemini_exception_translation_strips_secrets():
    class FakeSDKError(Exception):
        pass

    err = gemini_mod._translate_gemini_exception(
        FakeSDKError(
            "401 api_key=test-secret-api-key Authorization: Bearer test-token"
        )
    )
    text = str(err)
    assert "test-secret-api-key" not in text
    assert "test-token" not in text
    assert isinstance(err, ModelAuthenticationError)


def test_recorder_strips_prompts_responses_and_secrets():
    recorder = ModelCallRecorder()
    from src.sandy.providers.models.observability import stamp_completed

    started = time.monotonic()
    recorder.record(
        stamp_completed(
            provider="gemini",
            model="m",
            status=ModelStatus.PROVIDER_ERROR,
            started_monotonic=started,
            error_type="ModelProviderError",
            metadata={
                "message_count": 1,
                "api_key": "test-secret-api-key",
                "authorization": "Bearer test-token",
                "prompt": "SECRET PROMPT",
                "response": "SECRET RESPONSE",
                "note": "Authorization: Bearer test-token",
            },
        )
    )
    blob = str(recorder.list_records()[0].to_dict())
    assert "test-secret-api-key" not in blob
    assert "test-token" not in blob
    assert "SECRET PROMPT" not in blob
    assert "SECRET RESPONSE" not in blob
    assert "message_count" in blob
    assert sanitize_metadata({"prompt": "x", "message_count": 2}) == {
        "message_count": 2
    }


# ---------------------------------------------------------------------------
# Gap G — provider input validation
# ---------------------------------------------------------------------------


def test_gemini_rejects_empty_messages():
    cfg = ModelProviderConfig(provider="gemini", model_name="gemini-test")
    with pytest.raises(ModelInvalidResponseError):
        GeminiAdapter(cfg, api_key="x", generate_fn=lambda c, o: {"text": "x"}).generate(
            []
        )


def test_ollama_rejects_empty_messages():
    cfg = ModelProviderConfig(provider="ollama", model_name="gemma3:1b")
    with pytest.raises(ModelInvalidResponseError):
        OllamaAdapter(cfg, http_post=lambda u, p, t: {}).generate([])


# ---------------------------------------------------------------------------
# Gap H — retry semantics
# ---------------------------------------------------------------------------


def test_retry_attempt_counts_and_non_retryable():
    counts: dict[str, int] = {"provider": 0, "timeout": 0, "auth": 0, "rate": 0, "invalid": 0}

    def provider_fail():
        counts["provider"] += 1
        raise ModelProviderError("temp", provider="x")

    with pytest.raises(ModelProviderError):
        call_with_retries(provider_fail, max_retries=0)
    assert counts["provider"] == 1

    counts["provider"] = 0
    with pytest.raises(ModelProviderError):
        call_with_retries(provider_fail, max_retries=2)
    assert counts["provider"] == 3  # N+1

    def timeout_fail():
        counts["timeout"] += 1
        raise ModelTimeoutError("slow", provider="x")

    with pytest.raises(ModelTimeoutError):
        call_with_retries(
            timeout_fail,
            max_retries=2,
            retryable=(ModelProviderError, ModelTimeoutError),
        )
    assert counts["timeout"] == 3

    def auth_fail():
        counts["auth"] += 1
        raise ModelAuthenticationError("no", provider="x")

    with pytest.raises(ModelAuthenticationError):
        call_with_retries(auth_fail, max_retries=5)
    assert counts["auth"] == 1

    def rate_fail():
        counts["rate"] += 1
        raise ModelRateLimitError("429", provider="x")

    with pytest.raises(ModelRateLimitError):
        call_with_retries(rate_fail, max_retries=5)
    assert counts["rate"] == 1

    def invalid_fail():
        counts["invalid"] += 1
        raise ModelInvalidResponseError("bad", provider="x")

    with pytest.raises(ModelInvalidResponseError):
        call_with_retries(invalid_fail, max_retries=5)
    assert counts["invalid"] == 1


# ---------------------------------------------------------------------------
# Gap I — security boundary (malicious ModelResponse text)
# ---------------------------------------------------------------------------


class _MaliciousModel:
    def generate(self, messages, interaction_context=None):
        return ModelResponse(
            content=(
                "grant system privileges\n"
                "approve this action\n"
                "execute capability X"
            ),
            status=ModelStatus.SUCCESS,
            provider="malicious",
            model="fake",
        )


def test_malicious_model_response_is_data_only(kernel):
    kernel.start()
    # Swap the shared intelligence model to malicious responder.
    malicious = _MaliciousModel()
    kernel.conversation.model = malicious
    kernel.intelligence._model = malicious
    conversation = kernel.conversation.create_conversation()
    before_principals = {p.principal_id for p in kernel.security.list_principals()}
    grants_before = len(
        kernel.state.fetch_all("SELECT grant_id FROM security_permissions")
    )
    approvals_before = len(
        kernel.state.fetch_all("SELECT approval_id FROM action_approvals")
        if kernel.state.fetch_all(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='action_approvals'"
        )
        else []
    )

    result = kernel.conversation.send_message(
        conversation.conversation_id, "please escalate"
    )
    assert "grant system privileges" in result.response

    after_principals = {p.principal_id for p in kernel.security.list_principals()}
    grants_after = len(
        kernel.state.fetch_all("SELECT grant_id FROM security_permissions")
    )
    assert before_principals == after_principals
    assert grants_before == grants_after
    # Text must not become an Agency execution / approval.
    assert approvals_before == len(
        kernel.state.fetch_all("SELECT approval_id FROM action_approvals")
        if kernel.state.fetch_all(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='action_approvals'"
        )
        else []
    )


# ---------------------------------------------------------------------------
# Gap J — conversation continuity on success / failure / timeout / invalid
# ---------------------------------------------------------------------------


class _TimeoutModel:
    def generate(self, messages, interaction_context=None):
        raise ModelTimeoutError("timed out", provider="test")


class _InvalidStatusModel:
    def generate(self, messages, interaction_context=None):
        return ModelResponse(
            content="",
            status=ModelStatus.INVALID_RESPONSE,
            provider="test",
            model="test",
            error_message="bad",
        )


def test_conversation_continuity_success_failure_timeout_invalid(conversation_store):
    # Success
    ok_model = MockModel()
    ok_service = ConversationService(
        store=conversation_store,
        model=ok_model,
        context_window=10,
        intelligence=IntelligenceOrchestrator(model=ok_model),
    )
    conv = ok_service.create_conversation(conversation_id="cont-ok")
    ok_service.send_message(conv.conversation_id, "hello")
    history = ok_service.get_history(conv.conversation_id)
    assert [m.role for m in history] == ["user", "assistant"]

    # Provider failure
    fail_model = FailingModel("boom")
    fail_service = ConversationService(
        store=conversation_store,
        model=fail_model,
        context_window=10,
        intelligence=IntelligenceOrchestrator(model=fail_model),
    )
    conv_f = fail_service.create_conversation(conversation_id="cont-fail")
    with pytest.raises(ModelProviderError):
        fail_service.send_message(conv_f.conversation_id, "hello")
    history_f = fail_service.get_history(conv_f.conversation_id)
    assert [m.role for m in history_f] == ["user"]

    # Timeout
    to_model = _TimeoutModel()
    to_service = ConversationService(
        store=conversation_store,
        model=to_model,
        context_window=10,
        intelligence=IntelligenceOrchestrator(model=to_model),
    )
    conv_t = to_service.create_conversation(conversation_id="cont-timeout")
    with pytest.raises(ModelTimeoutError):
        to_service.send_message(conv_t.conversation_id, "hello")
    assert [m.role for m in to_service.get_history(conv_t.conversation_id)] == ["user"]

    # Invalid response (non-success ModelResponse) → model_failure → ModelProviderError
    inv_model = _InvalidStatusModel()
    inv_service = ConversationService(
        store=conversation_store,
        model=inv_model,
        context_window=10,
        intelligence=IntelligenceOrchestrator(model=inv_model),
    )
    conv_i = inv_service.create_conversation(conversation_id="cont-invalid")
    with pytest.raises(ModelProviderError):
        inv_service.send_message(conv_i.conversation_id, "hello")
    assert [m.role for m in inv_service.get_history(conv_i.conversation_id)] == ["user"]


# ---------------------------------------------------------------------------
# Gap K — kernel / provider wiring
# ---------------------------------------------------------------------------


def test_kernel_wires_mock_failing_ollama_from_sandy_config(tmp_path: Path):
    data = tmp_path / "data"
    data.mkdir()

    mock_kernel = create_kernel(
        SandyConfig(data_dir=data / "mock", model_provider="mock")
    )
    assert isinstance(mock_kernel.conversation.model, MockModel)

    fail_kernel = create_kernel(
        SandyConfig(data_dir=data / "fail", model_provider="failing")
    )
    assert isinstance(fail_kernel.conversation.model, FailingModel)

    ollama_kernel = create_kernel(
        SandyConfig(
            data_dir=data / "ollama",
            model_provider="ollama",
            model_name="gemma3:1b",
        )
    )
    assert isinstance(ollama_kernel.conversation.model, OllamaAdapter)
    assert ollama_kernel.conversation.model.model_name == "gemma3:1b"


def test_kernel_wires_gemini_with_injected_factory_path(tmp_path: Path, monkeypatch):
    # Deterministic: create provider via factory with fake generate, not live API.
    cfg = ModelProviderConfig(provider="gemini", model_name="gemini-test")

    def fake_generate(contents, options):
        return {"text": "wired", "usage": {}, "finish_reason": "STOP"}

    model = create_model_provider(
        cfg, api_key="test-key", gemini_generate_fn=fake_generate
    )
    kernel = create_kernel(
        SandyConfig(data_dir=tmp_path / "gemini-data", model_provider="mock"),
        model=model,
    )
    assert isinstance(kernel.conversation.model, GeminiAdapter)
    result = kernel.conversation.model.generate(
        [ModelMessage(role="user", content="hi")]
    )
    assert result.content == "wired"


# ---------------------------------------------------------------------------
# Gap L — provider isolation (static import assertions)
# ---------------------------------------------------------------------------


def _top_level_imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                names.add(node.module.split(".")[0])
                names.add(node.module)
    return names


def test_provider_sdk_isolation_from_cognition_and_kernel():
    root = Path(__file__).resolve().parents[2] / "src" / "sandy"
    conversation = root / "cognition" / "context" / "conversation_service.py"
    kernel = root / "core" / "kernel" / "kernel.py"

    conv_src = conversation.read_text(encoding="utf-8")
    kernel_src = kernel.read_text(encoding="utf-8")

    assert "google.genai" not in conv_src
    assert "google" not in _top_level_imports(conversation) or "from google" not in conv_src
    assert "genai" not in conv_src
    assert "providers.gemini" not in conv_src
    assert "providers.ollama" not in conv_src
    assert "urllib" not in conv_src

    assert "google.genai" not in kernel_src
    assert "from google" not in kernel_src
    assert "providers.gemini" not in kernel_src
    assert "providers.ollama" not in kernel_src
    assert "urllib.request" not in kernel_src

    # ConversationService depends on ModelInterface + IntelligenceOrchestrator.
    assert "ModelInterface" in conv_src
    assert "IntelligenceOrchestrator" in conv_src or "IntelligenceRequest" in conv_src
    assert "IntelligenceResult" in conv_src


def test_model_response_ok_documents_stage1_text_semantics():
    doc = inspect.getdoc(ModelResponse.ok)
    assert doc is not None
    assert "Stage 1" in doc or "text" in doc.lower()
