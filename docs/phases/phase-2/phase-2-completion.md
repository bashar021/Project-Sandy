# Phase 2 — Completion

## Status

Phase 2 — Intelligence & Context includes Stages 2A–2I, Stage 3 Context
Assembly, Stage 4 Memory & Knowledge Grounding, and **Stage 5 Reasoning +
Model Integration** (live-provider limitations from Stage 1 still apply).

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
| 4     | Memory & Knowledge Grounding             |
| 5     | Reasoning + Model Integration (hardened) |

See `stage-3-context-assembly.md`, `stage-4-memory-knowledge-grounding.md`, and
`stage-5-reasoning-model-integration.md`.

## Final architecture

```text
User → ConversationService → IntelligenceOrchestrator
         → ContextAssembler
              → MemoryGrounding → MemoryStore
              → KnowledgeGrounding → KnowledgeStore
         → ContextSnapshot
         → ReasoningEngine → ReasoningResult
         → ModelContext (deterministic ModelMessage build)
         → ModelInterface → ModelResponse
         → IntelligenceResult → ConversationService
         → Learning (bounded experience)
         → Controlled Agency (explicit propose/execute only)
```

Authorities remain separate: Context, Memory, Knowledge, Reasoning, Model,
Security, Agency, Learning, Identity, Persistence.

## Intentionally deferred (Phase 3+ / later Stage 6+)

- Advanced episodic/semantic/procedural memory intelligence
- Knowledge graphs, RAG, embeddings, vector search
- Autonomous agents / self-training / model routing
- Automatic trusted knowledge from model output

## Live provider note

Deterministic suite does not require Gemini/Ollama. Live provider smoke tests
remain opt-in (`SANDY_LIVE_MODEL_TESTS=1`) as established in Stage 1.
