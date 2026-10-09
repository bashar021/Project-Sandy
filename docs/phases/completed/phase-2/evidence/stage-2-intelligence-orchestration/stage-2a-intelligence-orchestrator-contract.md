# Phase 2 — Stage 2A

# Intelligence Orchestrator Contract

## 1. Purpose

Establish a clean architectural boundary for intelligence coordination without implementing the full Stage 2 pipeline.

```text
Sandy ≠ Model
IntelligenceOrchestrator ≠ Memory / Knowledge / Security / Agency
```

The orchestrator **coordinates**. Domain authorities remain separate.

## 2. Responsibility (Stage 2A)

- Accept a normalized `IntelligenceRequest`
- Return a normalized `IntelligenceResult`
- Depend on `ModelInterface` (provider-independent)
- Own the future handoff points for Context and Reasoning
- Fail closed with sanitized, provider-neutral errors

## 3. Non-responsibilities

The orchestrator does **not**:

- Persist conversation messages (ConversationService owns that)
- Grant permissions or approve actions
- Execute Agency tools
- Assemble advanced context / RAG / embeddings
- Implement reasoning algorithms (ReasoningEngine owns that)
- Import or select Gemini / Ollama / vendor SDKs
- Construct the full Sandy system (dependencies are injected)

## 4. Request contract

`IntelligenceRequest` (frozen):

| Field                 | Role                                  |
| --------------------- | ------------------------------------- |
| `input_text`          | Non-empty user/input text             |
| `conversation_id`     | Non-empty conversation identifier     |
| `request_id`          | Optional; auto-generated when omitted |
| `interaction_context` | Optional presentation context         |

Validation failures raise `IntelligenceValidationError`.

## 5. Result contract

`IntelligenceResult` (frozen) with `IntelligenceStatus`:

| Status               | Meaning                                          |
| -------------------- | ------------------------------------------------ |
| `success`            | Usable response text produced                    |
| `failure`            | Unexpected orchestration failure                 |
| `model_failure`      | Model/provider error or non-success model result |
| `validation_failure` | Invalid request / contract misuse                |

`ModelResponse` remains the provider-layer contract and may be attached when available. Provider SDK types never appear on the result.

## 6. Dependency boundaries

Stage 2A minimum:

```text
IntelligenceOrchestrator
        ↓
   ModelInterface
```

Kernel ownership:

```text
Kernel
 ├── ConversationService
 ├── ContextService
 ├── ReasoningEngine
 ├── ModelInterface (shared)
 └── IntelligenceOrchestrator  ← receives model; does not create subsystems
```

## 7. Security boundaries

- Model output remains untrusted data
- Orchestrator cannot grant permissions, approve actions, or change principals
- No autonomous Agency execution in Stage 2A
- Errors are sanitized (Stage 1 sanitization helpers)

## 8. Provider independence

Package location (Phase 2 canonical):

```text
src/sandy/cognition/orchestration/
├── __init__.py
├── requests.py
├── results.py
└── orchestrator.py
```

Must not import:

```text
GeminiAdapter, OllamaAdapter, google.genai, urllib Ollama client
```

Knows only:

```text
ModelInterface, ModelMessage, ModelResponse, ModelError
```

## 9. Conversation boundary

```text
ConversationService → message persistence + short-term history
IntelligenceOrchestrator → intelligence coordination
```

Stage 2A does **not** replace:

```text
ConversationService → ModelInterface
```

That cutover belongs to Stage 2F (Intelligent Conversation).

## 10. Context boundary

Future handoff (not implemented in 2A):

```text
IntelligenceRequest → ContextService / ContextPackage → …
```

Deferred: semantic retrieval, RAG, embeddings, vector search, knowledge extraction.

## 11. Reasoning boundary

Future handoff (not implemented in 2A):

```text
… → ReasoningEngine.reason(...) → model preparation → ModelInterface
```

Do not invent a second reasoning abstraction. Use existing `ReasoningEngine`.

## 12. Future Stage 2 pipeline

```text
User
 ↓
Interface
 ↓
Perception
 ↓
Conversation
 ↓
IntelligenceOrchestrator
 ↓
Context
 ↓
Reasoning
 ↓
ModelInterface
 ↓
ModelResponse
 ↓
IntelligenceResult
 ↓
Response
```

Stage 2A implements only the orchestrator contract and a bounded:

```text
IntelligenceRequest → ModelInterface → IntelligenceResult
```

path (`metadata.pipeline = "model_only"`).

## 13. Explicitly deferred

```text
Stage 2B+ context/reasoning wiring
Stage 3 Context Assembly
Stage 4 Memory & Knowledge Grounding
RAG / embeddings / vector stores
Intelligent routing / multi-model arbitration
Self-training / SandyModelAdapter
Autonomous tools / automatic approvals
ConversationService full cutover (Stage 2F)
```

## Package note

Phase 2 roadmap documents use `cognition/orchestration/`. Stage 2A places the `IntelligenceOrchestrator` contract there rather than inventing a parallel `intelligence/` package.
