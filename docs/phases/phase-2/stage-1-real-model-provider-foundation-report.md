# Phase 2 — Stage 1

# Real Model Provider Foundation — Completion Report

## 1. Executive Summary

Stage 1 delivers a provider-independent model gateway under `src/sandy/providers/models/`.

Sandy cognition continues to call `ModelInterface.generate(...)` and receives a normalized `ModelResponse`. Gemini and Ollama are adapters only. Mock and Failing models remain for offline, deterministic development and tests.

```text
Sandy ≠ Model
```

The model is untrusted computation. It cannot grant permissions, approve actions, or execute Agency tools.

**Stage 1 status: COMPLETE** (deterministic suite verified; live Gemini not run — no API key; live Ollama reachable but `gemma3:1b` not installed).

## 2. Baseline Before Changes

### Test count

```text
370 passed
0 failed
0 skipped
0 errors
```

### Existing model architecture

- `ModelMessage(role: str, content: str)`
- `ModelInterface.generate(...) -> str`
- `MockModel`, `FailingModel`
- Wired through `ConversationService` and `create_kernel(..., model=...)`

### Existing configuration

- `SandyConfig` without model provider fields
- Empty `example.env`

### Existing security boundary

- Agency + Security control action execution
- Conversation cannot mutate durable memory/security by itself (Phase 1)

## 3. Implementation Summary

### 1A ModelInterface audit

Protocol updated to return `ModelResponse` while remaining provider-independent.

### 1B Normalized messages

`ModelRole` enum (`system|user|assistant|tool`) + `ModelMessage` with validation.

### 1C Normalized responses

`ModelResponse`, `ModelStatus`, `ModelUsage` with provider/model/latency/metadata.

### 1D Configuration

Extended `SandyConfig` + `ModelProviderConfig` / `load_model_provider_config()` from env:

```text
MODEL_PROVIDER, MODEL_NAME, MODEL_TEMPERATURE, MODEL_MAX_TOKENS,
MODEL_TIMEOUT, MODEL_MAX_RETRIES, OLLAMA_BASE_URL, GEMINI_API_KEY
```

### 1E Gemini adapter

`GeminiAdapter` translates Sandy messages ↔ Gemini request/response. Uses official `google-genai` SDK in the default path; injectable `generate_fn` for unit tests.

### 1F Gemini live connection

Supported via opt-in `SANDY_LIVE_MODEL_TESTS=1` + `GEMINI_API_KEY`.

**Live Gemini test executed this session: NO** (GEMINI_API_KEY not set).

### 1G Ollama adapter

`OllamaAdapter` uses local HTTP `/api/chat`. Injectable `http_post` for unit tests.

### 1H Gemma 3 1B

Configuration default/example model name: `gemma3:1b` (not hard-coded into cognition).

**Live Gemma 3 1B tested this session: NO** — Ollama reachable, but installed models were `gemma:7b`, `llama3`, `mistral` (no `gemma3:1b`).

### 1I Errors and timeout

Normalized errors + `run_with_timeout` + selective `call_with_retries` (never retries auth/invalid/rate-limit).

### 1J Observability

`ModelCallRecorder` records request/provider/model/status/latency/usage/error_type. Strips credential-like metadata keys. Does not log prompt/response bodies by default.

### 1K Security

Model output remains data. Stage 1 test asserts conversation text does not alter principals/permissions. No model→Agency direct execution path added.

### 1L Provider switching

`create_model_provider(config)` selects mock/failing/gemini/ollama. ConversationService unchanged aside from consuming `ModelResponse.content`.

### 1M Acceptance

Deterministic acceptance criteria verified by full suite. Live provider criteria documented as not verified where credentials/models were unavailable.

## 4. Files Added

```text
src/sandy/providers/models/messages.py
src/sandy/providers/models/responses.py
src/sandy/providers/models/errors.py
src/sandy/providers/models/observability.py
src/sandy/providers/models/configuration.py
src/sandy/providers/models/interface.py
src/sandy/providers/models/mock.py
src/sandy/providers/models/failing.py
src/sandy/providers/models/factory.py
src/sandy/providers/models/providers/__init__.py
src/sandy/providers/models/providers/base.py
src/sandy/providers/models/providers/gemini.py
src/sandy/providers/models/providers/ollama.py
tests/unit/test_model_provider_stage1.py
requirements-models.txt
docs/phases/phase-2/stage-1-real-model-provider-foundation-report.md
```

## 5. Files Modified

```text
src/sandy/providers/models/model.py
src/sandy/providers/models/__init__.py
src/sandy/core/configuration/config.py
src/sandy/core/kernel/kernel.py
src/sandy/cognition/context/conversation_service.py
tests/unit/test_conversation_service.py
tests/unit/test_model_failure.py
example.env
```

## 6. Files Removed

```text
None.
```

## 7. Final Architecture

```text
                         SANDY
                           │
                           ▼
                    ModelInterface
                           │
                    ModelResponse
                           │
             ┌─────────────┴─────────────┐
             │                           │
             ▼                           ▼
      GeminiAdapter               OllamaAdapter
             │                           │
             ▼                           ▼
        Gemini API                  Ollama Runtime
                                         │
                                         ▼
                                    configured model
                                    (e.g. gemma3:1b)

Also: MockModel, FailingModel via create_model_provider()
```

## 8. Model Contract

| Type                                           | Purpose                     |
| ---------------------------------------------- | --------------------------- |
| `ModelRole` / `ModelMessage`                   | Normalized input            |
| `ModelResponse` / `ModelStatus` / `ModelUsage` | Normalized output           |
| `ModelError` hierarchy                         | Adapter-translated failures |
| `ModelProviderConfig`                          | Provider-neutral settings   |
| `create_model_provider`                        | Simple factory (no routing) |

Cognition must not import Gemini/Ollama SDK types.

## 9. Gemini

| Item                | Status                                                    |
| ------------------- | --------------------------------------------------------- |
| SDK/API             | `google-genai` (v2.x installed in local venv)             |
| Configured model    | via `MODEL_NAME` (not hard-coded in cognition)            |
| Deterministic tests | PASS (fake `generate_fn`)                                 |
| Live test           | NOT RUN (no `GEMINI_API_KEY`)                             |
| Failure behavior    | auth / rate-limit / invalid / timeout → normalized errors |

Manual live command:

```bash
export SANDY_LIVE_MODEL_TESTS=1
export GEMINI_API_KEY=...
export MODEL_PROVIDER=gemini
export MODEL_NAME=gemini-2.0-flash
.venv/bin/python -m pytest -q tests/unit/test_model_provider_stage1.py -k live_gemini
```

## 10. Ollama

| Item                                      | Status                             |
| ----------------------------------------- | ---------------------------------- |
| Runtime integration                       | HTTP `/api/chat`                   |
| Configured model                          | `MODEL_NAME` (example `gemma3:1b`) |
| Deterministic tests                       | PASS (fake HTTP)                   |
| Ollama installed/reachable (this machine) | YES                                |
| Gemma 3 1B available                      | NO (other models present)          |
| Live request tested                       | NO                                 |

Manual live command (after `ollama pull gemma3:1b`):

```bash
export SANDY_LIVE_MODEL_TESTS=1
export MODEL_PROVIDER=ollama
export MODEL_NAME=gemma3:1b
.venv/bin/python -m pytest -q tests/unit/test_model_provider_stage1.py -k live_ollama
```

## 11. Security Review

| Check                                            | Result                                      |
| ------------------------------------------------ | ------------------------------------------- |
| No API keys in source                            | PASS                                        |
| No API keys in SQLite                            | PASS (env-only)                             |
| No API keys in observability                     | PASS (recorder strips credential-like keys) |
| Provider cannot call Agency                      | PASS (no path added)                        |
| Provider cannot modify Security                  | PASS                                        |
| Model output is data                             | PASS (test + architecture)                  |
| No self-approval / privilege escalation via chat | PASS                                        |
| Timeouts/failures fail closed                    | PASS (no assistant write on model error)    |

## 12. Observability

Recorded: request_id, provider, model, status, started/completed, latency, usage, error_type, finish_reason, non-sensitive metadata.

Deliberately not logged by default: full prompts/responses, API keys, Authorization headers.

## 13. Testing

### Before

```text
370 passed
```

### After

```text
385 passed, 2 skipped
```

### Result

```text
passed: 385
failed: 0
skipped: 2   # live Gemini + live Ollama (opt-in)
errors: 0
```

Delta: +15 new deterministic Stage 1 tests (plus 2 skipped live markers).

## 14. Regression Verification

| Check                           | Result                         |
| ------------------------------- | ------------------------------ |
| Kernel start                    | PASS                           |
| CLI start + mock reply          | PASS                           |
| Conversation with MockModel     | PASS                           |
| Persistence / restart suite     | PASS (included in full pytest) |
| Security suite                  | PASS                           |
| SQLite identity `sandy-primary` | PASS                           |
| Schema version                  | 2 (unchanged)                  |

## 15. Acceptance Criteria

| Criterion                                  | Result       |
| ------------------------------------------ | ------------ |
| ModelInterface provider-independent        | PASS         |
| ModelMessage normalized                    | PASS         |
| ModelResponse normalized                   | PASS         |
| No provider types in cognition             | PASS         |
| Gemini adapter                             | PASS         |
| Ollama adapter                             | PASS         |
| MockModel available                        | PASS         |
| FailingModel available                     | PASS         |
| Config-driven provider/model/timeout/retry | PASS         |
| Credentials separated                      | PASS         |
| Gemini deterministic tests                 | PASS         |
| Gemini live test                           | NOT VERIFIED |
| Ollama deterministic tests                 | PASS         |
| Gemma 3 1B supported via config            | PASS         |
| Ollama live / Gemma live                   | NOT VERIFIED |
| Timeout / errors / retry                   | PASS         |
| Observability                              | PASS         |
| Security boundary intact                   | PASS         |
| Full suite passes                          | PASS         |
| Kernel / CLI                               | PASS         |

## 16. Known Limitations

- Live Gemini not verified in this environment (no key).
- Live `gemma3:1b` not verified (model not pulled).
- No intelligent routing / automatic fallback.
- No prompt/response audit logging (intentional).
- Token budgeting / context orchestration deferred to later stages.

## 17. Deferred Work

```text
Stage 2 — Intelligence Orchestration
Stage 3 — Context Assembly
Stage 4 — Memory & Knowledge Grounding
RAG / embeddings / vector stores
Self-training / SandyModelAdapter
Multi-model routing / cost routing
Automatic tool execution from model output
```

## 18. Stage 1 Final Status

```text
COMPLETE
```

Deterministic foundation is implemented, tested, and regression-safe. Live provider verification remains operator-driven where credentials/models are available.

## 19. Recommended Next Step

Proceed to **Phase 2 Stage 2 — Intelligence Orchestration** (single controlled intelligent interaction path). Do not implement it in this Stage 1 change set.
