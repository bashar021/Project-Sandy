# Phase 2 — Stage 3: Context Assembly

## Status

**IMPLEMENTED**

## 1. Purpose

Transform Phase 2 context handoff into a structured, deterministic, bounded
**Context Assembly** layer. The assembler selects and budgets contextual
information for one `IntelligenceRequest` without owning domain state.

## 2. Architecture

```text
User
 ↓
ConversationService
 ↓
IntelligenceRequest
 ↓
ContextAssembler
 ├── Identity
 ├── Current interaction
 ├── Current conversation
 ├── Recent conversation
 ├── Situation / World
 ├── Goals
 ├── Plans
 ├── Personality
 ├── Preferences
 ├── Relationships
 ├── Existing relevant memory
 └── Existing relevant knowledge
 ↓
ContextSnapshot
 ↓
ReasoningEngine
 ↓
ModelInterface
 ↓
IntelligenceResult
```

Canonical package: `src/sandy/cognition/context/`
Assembler: `src/sandy/cognition/context/assembly.py`

## 3. ContextService responsibility

`ContextService` remains the authority for contextual state and domain access.
It builds the underlying world/goals/plans/personality/memory slices via
`build_context_snapshot(...)`.

## 4. ContextAssembler responsibility

`ContextAssembler` owns:

- gathering via existing authorities (through ContextService + optional KnowledgeStore)
- selecting applicable context
- normalizing / bounding collections
- deterministic ordering
- provenance labeling (`assembly_sources`)
- producing the final `ContextSnapshot`

It does **not** own memory, knowledge, goals, personality, relationships,
security, reasoning, agency, or persistence.

`assemble(...)` is **read-only**: no persistence, no mutation, no model calls,
no Agency execution.

## 5. ContextSnapshot responsibility

Immutable (`frozen` dataclass) structured representation assembled for one
intelligence request. Additive Stage 3 fields:

| Field                 | Role                                            |
| --------------------- | ----------------------------------------------- |
| `request_id`          | Intelligence request id                         |
| `current_interaction` | Explicit current user input (`input_text`, ids) |
| `relevant_knowledge`  | Bounded existing knowledge items                |
| `assembly_sources`    | Ordered provenance labels                       |

Existing domain slices (identity, conversation, world, goals, plans,
personality, preferences, relationships, memories) continue to live on the
same snapshot model.

`ContextItem` provides a small normalized provenance helper when needed.

## 6. Data flow

1. `ConversationService` builds `IntelligenceRequest`
2. `IntelligenceOrchestrator` calls `ContextAssembler.assemble(request)`
3. Assembler uses `ContextService.build_context_snapshot` (required)
4. Assembler optionally selects knowledge via bounded lexical overlap
5. Collections are deduped by stable ids and capped by `ContextAssemblyLimits`
6. Snapshot is passed to `ReasoningEngine`, then `ModelInterface`

Fallback: if no assembler is injected, orchestrator still uses ContextService
directly (Stage 2D path).

## 7. Context sections

1. Identity (from Identity authority via ContextService)
2. Current interaction (from `IntelligenceRequest`)
3. Current conversation + bounded recent history
4. Situation / world
5. Goals / plans
6. Personality / preferences / relationships
7. Existing relevant memory (lexical / existing Memory mechanisms)
8. Existing relevant knowledge (optional lexical selection)

## 8. Priority / order

Deterministic priority reflected in `assembly_sources` and collection order:

1. Current interaction
2. Current conversation
3. Recent conversation
4. Situation / world
5. Goals
6. Plans
7. Personality
8. Preferences
9. Relationships
10. Memory
11. Knowledge

No ML ranking, embeddings, or opaque scores.

## 9. Limits

`ContextAssemblyLimits` (kernel-wired from config where applicable):

| Cap                           | Default                     |
| ----------------------------- | --------------------------- |
| `max_recent_conversation`     | conversation context window |
| `max_goals`                   | 5                           |
| `max_plans`                   | 5                           |
| `max_preferences`             | 10                          |
| `max_relationships`           | 20                          |
| `max_memories`                | 5                           |
| `max_knowledge_items`         | 5                           |
| `max_world_entities_per_list` | 10                          |

Token-level optimization is deferred.

## 10. Provenance

`assembly_sources` lists which section authorities contributed. Collection
items retain their domain identifiers (`message_id`, `memory_id`,
`knowledge_id`, etc.) for explainability.

## 11. Required vs optional context

### Required

- Valid `IntelligenceRequest` (`request_id`, `conversation_id`, `input_text`)
- Conversation-backed ContextService snapshot

Required failure → `ContextAssemblyError` → `IntelligenceResult.FAILURE` →
reasoning and model are **not** called.

### Optional

- Knowledge lexical selection (degrades to empty on failure)
- Empty secondary collections when authorities have no applicable items

## 12. Privacy / isolation

Assembly is scoped to `request.conversation_id`. Recent conversation for
conversation A must not include private turns from conversation B.
Cross-conversation memory, if present via Memory authority, still respects
existing memory/security boundaries.

## 13. Security boundaries

Context is data, not authority.

Never:

```text
Context → permission / approval / principal / credential / Agency execution
```

Pipeline remains:

```text
Context → Reasoning → Model → ActionCandidate → Agency → Security
```

## 14. Failure behavior

| Case                          | Behavior                                    |
| ----------------------------- | ------------------------------------------- |
| Invalid request               | `ContextAssemblyError` / validation failure |
| Missing conversation          | Required failure; no reasoning/model        |
| Knowledge store error         | Optional; empty knowledge                   |
| Reasoning/model after success | Unchanged Stage 2E+ behavior                |

Observability uses ids/counts/statuses only — no prompt/context content in
logs or result metadata.

## 15. Testing

Dedicated suite: `tests/unit/test_context_assembly_stage3.py`

Covers immutability, determinism, limits, required failure, isolation,
side-effect absence, orchestrator→reasoning snapshot handoff, security
non-escalation, provider isolation, and bounded knowledge selection.

## 16. Deferred functionality

Not implemented in Stage 3:

- RAG / embeddings / vector DBs / semantic retrieval
- Knowledge graphs / automatic knowledge or memory extraction
- Memory consolidation / decay / revival / graph ranking
- Phase 2 Stage 4+ / Phase 3 / autonomous agents / model routing
