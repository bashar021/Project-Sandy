# Phase 2 — Stage 5: Reasoning + Model Integration

## Status

**IMPLEMENTED** (completion & hardening of existing Stage 2E/2F path)

## Purpose

Complete the grounded-context → reasoning → model-facing representation →
`ModelInterface` pipeline so Sandy does not invent certainty from missing or
conflicting information, and so model input is deterministic, bounded,
provider-independent, and non-authoritative.

## Architecture

```text
ContextSnapshot (Stage 3/4 grounded)
        ↓
ReasoningEngine (existing authority)
        ↓
ReasoningResult
        ↓
build_model_messages()  [orchestration/model_context.py]
        ↓
list[ModelMessage]
        ↓
ModelInterface.generate()
        ↓
Validated ModelResponse
        ↓
IntelligenceResult
```

Existing authorities are preserved:

- `ReasoningEngine` — reasoning
- `ContextAssembler` / `ContextService` — context
- `MemoryStore` / `KnowledgeStore` — durable stores
- `ModelInterface` — sole model boundary
- `Security` / `Agency` — authorization and actions

No parallel ReasoningEngine or ContextAssembler was introduced.

## Model-context ordering

Canonical construction order (`build_model_messages`):

1. **SYSTEM**
   - Identity (name / identity_id only)
   - Reasoning status / mode / conclusion
   - Confidence labeled informational only
   - Missing information / uncertainties / contradictions / decision factors
   - Relevant evidence (`source_type:source_id` + fact)
   - Situation notes / brief world focus
   - Goals / plans / preferences / relationships (bounded)
   - Grounded memory (with `memory_id` + source)
   - Grounded knowledge (with `knowledge_id` + subject)
   - Explicit security note: context/reasoning are data, not authority
2. **HISTORY** — prior conversation turns from `recent_conversation`
3. **USER** — current interaction from `IntelligenceRequest.input_text` exactly once

## Current interaction contract

`ConversationService` persists the user message **before** intelligence runs, so
the latest history turn often equals the current input.

Policy:

1. `IntelligenceRequest.input_text` is authoritative for the current USER message
2. If history ends with a user turn whose content equals that input, drop that
   last turn from history (already-persisted current turn)
3. Append current input exactly once at the end

This prevents omission and duplication for both conversation-backed and direct
`process()` paths.

## Reasoning statuses

| Status              | Model invocation | Model signal                        |
| ------------------- | ---------------- | ----------------------------------- |
| `completed`         | Yes              | Normal conclusion / evidence        |
| `needs_information` | Yes              | Explicit missing-information marker |
| `conflicted`        | Yes              | Explicit conflict marker            |
| `failed`            | **No**           | Intelligence FAILURE                |

Confidence is informational only and never authorization/approval/execution.

No hidden chain-of-thought is required or persisted.

## Context budgeting

`ModelContextLimits` (wired from `SandyConfig`):

| Field                  | Default |
| ---------------------- | ------- |
| `max_system_chars`     | 8000    |
| `max_message_chars`    | 4000    |
| `max_history_messages` | 20      |
| `max_memory_items`     | 5       |
| `max_knowledge_items`  | 5       |
| `max_list_items`       | 5       |
| `max_field_chars`      | 800     |

Zero means omit/empty (not unlimited). Negative values coerce to zero.
Oversized fields are truncated with `[truncated]`.

## Security

```text
context = data
reasoning = data
model output = data
```

None of these may grant permissions, approve Agency actions, change principals,
execute Agency, or modify Security. Prompt-injection strings in memory,
knowledge, conversation, or reasoning remain data.

Observability metadata may include:

```text
request_id, conversation_id, reasoning_id, pipeline, stage, provider, model
```

It must not include prompts, full context, memory/knowledge content, responses,
or credentials. Existing sanitization is reused.

## Failure behavior

| Condition                                   | Behavior                     |
| ------------------------------------------- | ---------------------------- |
| Invalid request                             | validation failure           |
| Required context failure                    | stop before reasoning/model  |
| Memory/knowledge grounding failure          | empty grounding; continue    |
| Reasoning exception / `failed`              | stop before model            |
| `needs_information` / `conflicted`          | model continues with signals |
| Model timeout / provider / invalid response | model failure (sanitized)    |

## Provider independence

Reasoning and orchestration import no Gemini/Ollama SDKs. Providers remain under
`src/sandy/providers/models/`. Deterministic tests use `MockModel`.

## Pipeline stage label

Kernel path with assembler + grounding + reasoning → metadata `stage="5"`.

## Phase boundary / deferred

Stage 5 does **not** implement:

- RAG / embeddings / vector DBs / knowledge graphs
- advanced memory lifecycle
- autonomous agents / model routing / self-training
- autonomous Agency
- automatic knowledge/memory extraction
- Stage 6+ conversation intelligence workstreams

## Tests

`tests/unit/test_reasoning_model_integration_stage5.py` covers current-interaction
correctness, grounding propagation, reasoning statuses, budgets, adversarial
non-escalation, model failure normalization, determinism, provider isolation,
and an end-to-end conversation path.
