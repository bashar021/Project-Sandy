# Phase 2 — Stage 2D

# Context Handoff

## Purpose

Establish a clean handoff between `IntelligenceOrchestrator` and existing
`ContextService` without building advanced context assembly.

```text
IntelligenceRequest
        ↓
ContextService.build_context_snapshot(conversation_id=...)
        ↓
ContextSnapshot
        ↓
(continues to Reasoning / Model in later stages)
```

## Responsibility

| Layer                    | Owns                                 |
| ------------------------ | ------------------------------------ |
| ContextService           | Context assembly (`ContextSnapshot`) |
| IntelligenceOrchestrator | Coordination / failure normalization |

## Failure

Context construction errors → `IntelligenceResult.FAILURE` (sanitized).
Model is **not** called after context failure.

## Privacy

Context contents are never placed in `IntelligenceResult.metadata`.

## Deferred

RAG, embeddings, vector search, semantic memory retrieval (Stage 3 / Phase 3).
