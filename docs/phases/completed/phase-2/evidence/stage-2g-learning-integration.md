# Phase 2 — Stage 2G

# Learning Integration

## Purpose

Connect existing `LearningService` to the intelligence/conversation lifecycle
without treating every model response as durable knowledge.

```text
Conversation success
        ↓
LearningService.record_intelligence_interaction(...)
        ↓
Experience (conversation)  — no Memory/Knowledge write
```

## Authority

| Layer                    | Owns                                                             |
| ------------------------ | ---------------------------------------------------------------- |
| LearningService          | Experiences, signals, corrections                                |
| ConversationService      | Calls learning after successful assistant persist (non-blocking) |
| IntelligenceOrchestrator | Does not implement learning algorithms                           |

## Rules

- Successful intelligence may record a correlated experience (`request_id`, `conversation_id`).
- Model output is **never** auto-written to Memory or Knowledge.
- Explicit corrections remain `LearningService.apply_correction` only.
- Learning failure after a successful assistant response does **not** corrupt the turn.
- Learning outcome payloads omit prompts, responses, and secrets.

## Deferred

Semantic extraction, automatic knowledge discovery, Phase 3 memory intelligence.
