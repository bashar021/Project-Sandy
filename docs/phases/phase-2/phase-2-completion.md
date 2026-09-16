# Phase 2 — Completion

## Status

Phase 2 — Intelligence & Context includes Stages 2A–2I, Stage 3 Context
Assembly, Stage 4 Memory & Knowledge Grounding, Stage 5 Reasoning + Model
Integration, and **Stages 6–7 Intelligent Conversation + Learning Integration**
(live-provider limitations from Stage 1 still apply).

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
| 6–7   | Intelligent Conversation + Learning      |

See `stage-6-7-intelligent-conversation-learning.md`.

## Final architecture

```text
User → ConversationService
         → ConversationIntelligence (topic/intent/refs)
         → IntelligenceOrchestrator
              → ContextAssembler (+ grounding)
              → ReasoningEngine
              → ModelContext → ModelInterface
         → Assistant persistence
         → LearningService (experience/signals/candidates)
         → Controlled Agency (explicit propose/execute only)
```

Authorities remain separate: Conversation, Context, Memory, Knowledge,
Reasoning, Learning, Personality, Security, Agency, Model, Persistence.

## Intentionally deferred (Phase 3+ / Stage 8+)

- Advanced episodic/semantic/procedural memory intelligence
- Knowledge graphs, RAG, embeddings, vector search
- Autonomous agents / self-training / model routing
- Automatic trusted knowledge from model output

## Live provider note

Deterministic suite does not require Gemini/Ollama. Live provider smoke tests
remain opt-in (`SANDY_LIVE_MODEL_TESTS=1`) as established in Stage 1.
