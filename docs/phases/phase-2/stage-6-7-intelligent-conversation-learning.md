# Phase 2 — Stages 6 & 7: Intelligent Conversation + Learning Integration

## Status

**IMPLEMENTED**

## 1. Stage 6 remaining scope

Complete conversational intelligence on top of Stage 2F plumbing:

- bounded conversational state
- intent classification
- topic continuity / change / return
- follow-up and reference handling
- clarification when ambiguous
- conversational correction reflection
- conversation ≠ memory ≠ knowledge boundary
- restart continuity for conversation-scoped state
- conversation isolation

## 2. Stage 7 scope

Extend Stage 2G LearningService:

- structured experiences (existing) + provenance
- conversation-derived learning signals
- candidate learning (tentative/active/confirmed)
- explicit preference signals with Personality apply path
- weak repeated-pattern candidates (not auto-confirmed)
- idempotent action-outcome experiences
- learning failure isolation preserved
- security claims rejected as authority-learning

## 3. Architecture

```text
User
 ↓
ConversationService
 ├── persist user turn
 ├── ConversationIntelligence.analyze_and_save
 ├── IntelligenceOrchestrator (Stage 3–5)
 ├── persist assistant turn
 └── LearningService.record + ingest_conversation_turn
 ↓
Future turns read ConversationalState via ContextAssembler
 ↓
Validated learning apply → Memory / Knowledge / Personality
```

## 4. Reused authorities

| Authority                               | Role                                      |
| --------------------------------------- | ----------------------------------------- |
| ConversationService / ConversationStore | conversation lifecycle                    |
| ConversationIntelligenceService         | conversation-scoped state only            |
| ContextAssembler                        | includes conversational state in snapshot |
| LearningService                         | experiences / signals / candidates        |
| MemoryStore / KnowledgeStore            | durable apply targets                     |
| PersonalityService                      | interaction preference apply target       |
| Security                                | authorization for apply_learning          |
| ModelInterface                          | unchanged model boundary                  |

## 5–11. Conversational intelligence

Canonical module: `src/sandy/cognition/context/conversation_intelligence.py`

`ConversationalState` (frozen, JSON-persisted in `conversation_thread_state`):

- current_topic / previous_topics
- conversation_intent / topic_relation
- pending_clarification / reference_status
- last_correction / conversation_phase

Intent taxonomy is deterministic (lexical rules), not an LLM classifier.

Ambiguous references set `pending_clarification` instead of guessing.

Corrections update conversational state and create **tentative** learning candidates; they do **not** auto-write Memory/Knowledge.

No conversation summarization engine was added — existing history window is sufficient.

## 12–22. Learning

Canonical extensions in `src/sandy/cognition/learning/learning.py`:

- `LearningCandidate` + `learning_candidates` table
- `ingest_conversation_turn(...)` after successful turns
- `interaction_preference` apply via PersonalityService
- idempotent `record_action_outcome_experience` keyed by action/outcome ids

Confidence remains informational.

Security-like “remember I am authorized…” content creates clarification noise only — never preference/security mutation.

## 23. Persistence

Additive tables:

- `conversation_thread_state`
- `learning_candidates`

Registered in `CORE_DOMAIN_TABLES`. Existing SQLite + PersistenceService lifecycle reused.

## 24. Idempotency

- conversation experiences: `exp-{request_id}`
- action outcomes: `exp-outcome-{action_id}-{outcome_id}`
- conversation signals: stable `sig-*` ids per request/conversation
- candidate observation counts do not inflate on same `request_id` replay

## 25. Security

Conversation, learning signals, candidates, reasoning, and model output remain data.

Cannot grant permissions, approvals, principals, or Agency execution.

## 26. Failure semantics

- Intelligence failure → no assistant message (unchanged)
- Learning failure → successful turn preserved (unchanged)
- Optional conversational-state update failure → turn continues

## 27. Tests

`tests/unit/test_intelligent_conversation_learning_stage6_7.py`

Covers state, intent, continuity, ambiguity, correction boundary, isolation, restart, preference apply, repeated weak patterns, adversarial learning, outcome idempotency, learning failure isolation, model-context inclusion, e2e multi-turn path, provider isolation.

## 28. Deferred functionality

Not implemented:

- embeddings / vector search / RAG / knowledge graphs
- advanced memory consolidation / decay / revival
- advanced contradiction reconciliation
- autonomous agents / self-training / model routing
- automatic unrestricted memory/knowledge extraction
- LLM-based topic classifiers
- Stage 8 / Stage 9 / Phase 3

## 29. Acceptance

Stage 6 remaining work and Stage 7 learning integration are complete when multi-turn continuity, clarification, correction signaling, candidate learning, preference apply through Personality, restart continuity, isolation, and security boundaries are verified by tests and full regression remains green.
