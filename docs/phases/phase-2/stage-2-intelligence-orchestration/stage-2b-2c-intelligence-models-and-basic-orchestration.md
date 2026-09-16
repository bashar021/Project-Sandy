# Phase 2 — Stage 2B + Stage 2C

# Intelligence Request/Response Models + Basic Orchestration Pipeline

## Purpose

Turn the Stage 2A orchestrator boundary into a small, real, deterministic
intelligence execution path:

```text
IntelligenceRequest
        ↓
Validation
        ↓
ModelMessage(USER)
        ↓
ModelInterface.generate()
        ↓
ModelResponse
        ↓
Normalization
        ↓
IntelligenceResult
```

Stage 2C is intentionally **model-only**. Context assembly and Reasoning
execution are deferred.

---

## Stage 2B — IntelligenceRequest

Location: `src/sandy/cognition/orchestration/requests.py`

Immutable frozen dataclass.

| Field                 | Meaning                                                |
| --------------------- | ------------------------------------------------------ |
| `input_text`          | Non-empty user/input text (stripped)                   |
| `conversation_id`     | Non-empty conversation identifier                      |
| `request_id`          | Explicit or auto-generated `intel-req-<hex>`           |
| `interaction_context` | Optional; passed through to `ModelInterface` unchanged |

### Validation

Rejects empty/whitespace `input_text`, `conversation_id`, and blank explicit
`request_id`. Generated IDs are never derived from input text.

### Not a ConversationTurn

`IntelligenceRequest` means “perform an intelligence operation.”
It does **not** persist conversation messages. That remains
`ConversationService` / conversation-domain responsibility.

---

## Stage 2B — IntelligenceResult / IntelligenceStatus

Location: `src/sandy/cognition/orchestration/results.py`

| Status               | Meaning                                          |
| -------------------- | ------------------------------------------------ |
| `success`            | Usable response text produced                    |
| `failure`            | Unexpected orchestration failure                 |
| `model_failure`      | Model/provider error or unusable `ModelResponse` |
| `validation_failure` | Invalid Sandy request                            |

Factories: `success()`, `model_failure()`, `validation_failure()`, `failure()`.

Relationship:

```text
ModelResponse  = what the model/provider returned
IntelligenceResult = what Sandy's intelligence pipeline concluded
```

Only the provider-independent `ModelResponse` may be attached — never SDK types.
Error messages are sanitized (Stage 1 sanitization).

---

## Stage 2C — Basic orchestration algorithm

Location: `src/sandy/cognition/orchestration/orchestrator.py`

```text
1. Validate request (never call the model with empty input)
2. Create [ModelMessage(role=USER, content=input_text)]
3. Call ModelInterface.generate(..., interaction_context=...)
4. On ModelError → IntelligenceResult.MODEL_FAILURE (sanitized)
5. On unexpected Exception → IntelligenceResult.FAILURE
6. If not model_response.ok → MODEL_FAILURE
7. Else SUCCESS with exact model content (no rewriting)
```

Metadata (safe/minimal):

```text
pipeline = "model_only"
stage = "2c"
request_id
provider / model when known
```

Never places prompts, responses, API keys, or Authorization material in metadata.

---

## Dependency injection

```text
create_kernel()
  ├── model = create_model_provider(...)
  ├── conversation = ConversationService(..., model=model)
  └── intelligence = IntelligenceOrchestrator(model=model)
```

Shared model instance. Orchestrator does not read env or call the provider factory.

---

## Boundaries

### Security

Model output is data only. No permission grants, approvals, Agency execution,
or principal changes from `process()`.

### Persistence

`process()` does not write conversation messages, memory, knowledge, goals,
security, or Agency outcomes.

### ConversationService

Direct `ConversationService → ModelInterface` remains until Stage 2F.

### Context / Reasoning

Not invoked in Stage 2C. Future pipeline:

```text
Request → Context → Reasoning → ModelInterface → Result
```

---

## Explicitly deferred

```text
Context Assembly — Stage 2D / Stage 3
Reasoning integration — later Stage 2 / Stage 5
Memory & Knowledge grounding — Stage 4
Intelligent Conversation cutover — Stage 2F
Agency / Learning integration — later
RAG / embeddings / vector search — later
```

---

## Tests

- `tests/unit/test_intelligence_orchestrator_stage2a.py` — Stage 2A contract
- `tests/unit/test_intelligence_orchestrator_stage2b_2c.py` — Stage 2B/2C coverage
