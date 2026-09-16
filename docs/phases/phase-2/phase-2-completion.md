# Phase 2 — Completion

## Status

Phase 2 — Intelligence & Context is **COMPLETE** through Stage 2I, with
**Stage 3 Context Assembly** implemented as the structured context layer on
top of Stage 2D handoff (live-provider limitations from Stage 1 still apply).

## Stages delivered

| Stage | Title                                    |
| ----- | ---------------------------------------- |
| 2A    | Intelligence Orchestrator Contract       |
| 2B    | Intelligence Request/Response Models     |
| 2C    | Basic Orchestration Pipeline             |
| 2D    | Context Handoff                          |
| 2E    | Reasoning + Model Integration            |
| 2F    | Intelligent Conversation Path            |
| 2G    | Learning Integration                     |
| 2H    | Controlled Agency Integration            |
| 2I    | Evaluation, Security Hardening & Closure |
| 3     | Context Assembly                         |

See `stage-3-context-assembly.md` for Stage 3 details.

## Final architecture

```text
User → ConversationService → IntelligenceOrchestrator
         → ContextAssembler → ContextSnapshot
         → ReasoningEngine → ModelInterface
         → IntelligenceResult → ConversationService
         → Learning (bounded experience)
         → Controlled Agency (explicit propose/execute only)
```

`ContextService` remains contextual-state authority; `ContextAssembler`
selects/bounds/provenance-labels for intelligence. Other authorities remain
separate: Memory, Knowledge, Security, Agency, Learning, Identity, Persistence.

## Intentionally deferred (Phase 3+)

- Advanced episodic/semantic/procedural memory intelligence
- Knowledge graphs, RAG, embeddings, vector search
- Autonomous agents / self-training / model routing
- Automatic trusted knowledge from model output

## Live provider note

Deterministic suite does not require Gemini/Ollama. Live provider smoke tests
remain opt-in (`SANDY_LIVE_MODEL_TESTS=1`) as established in Stage 1.
