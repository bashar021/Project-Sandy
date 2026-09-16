# Phase 2 — Stage 2F

# Intelligent Conversation Path

## Purpose

Cut over the normal conversation path to the intelligence pipeline.

```text
User input
 ↓
ConversationService  (persist user message)
 ↓
IntelligenceRequest
 ↓
IntelligenceOrchestrator
 ↓
Context → Reasoning → ModelInterface
 ↓
IntelligenceResult
 ↓
ConversationService  (persist assistant on success only)
 ↓
ConversationTurnResult
```

## Responsibilities

| Layer                    | Owns                                              |
| ------------------------ | ------------------------------------------------- |
| ConversationService      | Conversation identity, user/assistant persistence |
| IntelligenceOrchestrator | Context + Reasoning + Model coordination          |
| ContextService           | ContextSnapshot                                   |
| ReasoningEngine          | Reasoning                                         |
| ModelInterface           | Provider-neutral generation                       |

## Kernel wiring

```text
model → ConversationService.model
model + context + reasoning → IntelligenceOrchestrator
conversation.intelligence = intelligence  (after context exists)
```

Shared model instance. Direct `ConversationService → ModelInterface` path removed
from `send_message`.

## Failure semantics

| Case              | User msg  | Assistant msg |
| ----------------- | --------- | ------------- |
| Success           | persisted | persisted     |
| Model failure     | persisted | not persisted |
| Context failure   | persisted | not persisted |
| Reasoning failure | persisted | not persisted |

## Request correlation

One `request_id` generated in ConversationService and passed through
`IntelligenceRequest` → result.

## Deferred

Agency execution, automatic memory/knowledge writes, Stage 3 advanced context.
