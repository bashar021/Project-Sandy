# Phase 2 — Final Architecture

## Purpose

Sandy Phase 2 uses Phase 1 foundations together during real interaction.

## Composition root

`create_kernel` / `SandyKernel` owns dependency injection for:

ModelInterface, ContextService, ContextAssembler, grounding services,
ReasoningEngine, LearningService, Security, Agency, ActionIntelligence,
ConversationService, PersistenceService.

## Pipeline

```text
Interface / Perception
        ↓
ConversationService
        ↓
IntelligenceOrchestrator
        ↓
ContextAssembler
  (+ MemoryGrounding / KnowledgeGrounding)
        ↓
ReasoningEngine
        ↓
ModelContext → ModelInterface → Provider
        ↓
IntelligenceResult
        ├──→ assistant response (success only)
        └──→ explicit Action Intelligence (optional)
                    ↓
              Agency + Security + Approval
                    ↓
              Outcome → Learning
```

## Authority boundaries

| Concern           | Authority                         |
| ----------------- | --------------------------------- |
| Identity          | Identity                          |
| Memory writes     | MemoryStore                       |
| Knowledge writes  | KnowledgeStore                    |
| Context selection | ContextAssembler / ContextService |
| Reasoning records | ReasoningEngine                   |
| Authorization     | Security                          |
| Execution         | Agency                            |
| Approval          | Agency approval mechanism         |
| Learning signals  | LearningService                   |
| Model calls       | ModelInterface                    |

Data (model/memory/knowledge/reasoning/conversation/learning candidates)
**never** grants authority.

## Stage 8/9 Agency notes

- ActionCandidate is proposal-only.
- Approval binds `action_id` **and** `parameters_digest`.
- Timeout → `unknown` (no blind retry).
- Built-in capabilities survive restart; custom executors are in-process.

## Identity → Model Context

`ContextSnapshot.identity` (from Identity authority) is rendered into a
model-facing **identity contract** by `build_model_messages`. Providers remain
replaceable computation; they must not redefine Sandy’s identity.

## Compatibility shims (KEEP for Phase 2)

- Orchestrator ContextService fallback when assembler not injected (tests).
- Assembler legacy knowledge selection without grounding (tests).

Deprecate in Phase 3 only with explicit migration.
