# Phase 2 — Stage 4: Memory & Knowledge Grounding

## Status

**IMPLEMENTED**

## 1. Purpose

Connect Sandy's **existing** Memory and Knowledge authorities to the
intelligence/context pipeline so relevant stored information can ground
reasoning and the model.

This stage is **grounding only** — not Phase 3 advanced memory/knowledge
intelligence.

## 2. Architecture

```text
User
 ↓
ConversationService
 ↓
IntelligenceRequest
 ↓
ContextAssembler
 ├── MemoryGroundingService ──→ MemoryStore
 └── KnowledgeGroundingService → KnowledgeStore
 ↓
ContextSnapshot (grounded memories + knowledge)
 ↓
ReasoningEngine
 ↓
ModelInterface
 ↓
IntelligenceResult
```

Canonical module: `src/sandy/cognition/context/grounding.py`

## 3. Memory authority

`MemoryStore` remains the authority for memory creation, persistence,
retrieval, correction, and lifecycle.

Stage 4 uses `MemoryStore.search_relevant(...)` (existing deterministic
lexical ranking). It does not redesign Memory.

**Existing scope:** Memory records have no `conversation_id`. They are
globally reusable durable memories under the current Memory authority.
Conversation-private isolation continues to apply to conversation turns via
ConversationService / ContextAssembler, not via inventing memory ownership
fields.

## 4. Knowledge authority

`KnowledgeStore` remains the authority for knowledge persistence and
lifecycle (`remember` / `recall` / `recall_all` / `update` / `forget`).

Knowledge is globally reusable under the current Knowledge model (subject +
content; no conversation scoping column).

## 5. MemoryGroundingService

Read-only selection layer:

1. Accept `GroundingRequest`
2. Empty/whitespace query → empty result
3. `limit <= 0` → empty result
4. Call `MemoryStore.search_relevant`
5. Normalize to `MemoryGroundingItem` (preserve ids, source, type, timestamps,
   relevance score from `MemoryMatch`; `confidence=None` — not fabricated)
6. Dedupe by `memory_id`, bound by limit

Must not create/update/delete/correct memory.

## 6. KnowledgeGroundingService

Read-only selection layer:

1. Accept `GroundingRequest`
2. Empty query with no subject/entities → empty result
3. `limit <= 0` → empty result
4. `recall_all()` candidates
5. Deterministic scoring: exact subject match, project/entity token presence,
   lexical token overlap, stable `knowledge_id` tie-break
6. Normalize to `KnowledgeGroundingItem`

Must not create/update/delete/merge knowledge.

## 7. GroundingRequest

Immutable request:

```text
request_id, conversation_id, query, subject?, project_id?, entity_ids?
```

Built from `IntelligenceRequest` via `grounding_request_from_intelligence`.
Entity IDs are deduped and sorted deterministically.

## 8. GroundingResult

Optional combined container:

```text
memories, knowledge, sources, diagnostics
```

Memory and knowledge remain separate epistemic categories.

## 9. Retrieval mechanism

| Domain    | Mechanism                                            |
| --------- | ---------------------------------------------------- |
| Memory    | Existing `search_relevant` lexical ranking           |
| Knowledge | `recall_all` + deterministic lexical/subject ranking |

No embeddings, vector DB, RAG infrastructure, or LLM-judged retrieval.

## 10. Deterministic relevance

Explainable ordering only. Same request + store state → same ordered results.
Ties broken by stable identifiers.

## 11. Limits

Reuses Stage 3 `ContextAssemblyLimits`:

- `max_memories`
- `max_knowledge_items`

Zero means **none** (not unlimited).

## 12. Provenance

Preserved where present on authoritative models:

- `memory_id` / `knowledge_id`
- `source` / `memory_type` / `knowledge_type`
- `created_at` / `updated_at`
- `relevance_score` / `matched_terms` from existing search

No fabricated confidence.

## 13. Privacy

- Conversation turns remain conversation-scoped (Stage 3 isolation).
- Memory/Knowledge follow existing global scope of those authorities.
- Grounding must not invent broader authorization.

## 14. Security

Grounded content is **data**, never authority.

Cannot grant permissions, approve Agency actions, change principals, execute
Agency, or bypass Security. Prompt-injection strings in stored memory/knowledge
remain data.

## 15. Failure behavior

| Failure                 | Behavior                             |
| ----------------------- | ------------------------------------ |
| Memory grounding        | Optional → empty memories; continue  |
| Knowledge grounding     | Optional → empty knowledge; continue |
| Required ContextService | Stage 3: FAILURE; no reasoning/model |
| Reasoning / Model       | Unchanged Stage 2 semantics          |

## 16. Side-effect guarantees

Grounding performs **zero** writes:

- no memory/knowledge create/update/delete
- no conversation writes
- no LearningService calls
- no Agency calls
- no ModelInterface calls

## 17. Tests

`tests/unit/test_memory_knowledge_grounding_stage4.py`

Covers request immutability, selection/limits/determinism, partial failure,
snapshot integration, e2e conversation path, prompt-injection security,
provider isolation, and zero-limit edge cases.

## 18. Phase 3 boundary

Stage 4 does **not** implement Phase 3 advanced memory/knowledge intelligence.

## 19. Deferred functionality

Not implemented:

- embeddings / vector DBs / semantic retrieval / advanced RAG
- knowledge graphs
- automatic memory or knowledge extraction
- memory consolidation / decay / revival / evolution
- contradiction reconciliation / learned ranking
- autonomous memory management
- Stage 5+ / Phase 3 workstreams
