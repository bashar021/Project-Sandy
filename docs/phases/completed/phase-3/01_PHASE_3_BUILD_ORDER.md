# Phase 3 — Build Order and Stage Gates

## Delivery rule

Build Phase 3 as additive, independently verifiable stages. A stage may begin
only when its dependency contracts and migration tests are green. Do not begin
with a model prompt or vector database; begin with truth, provenance, and
lifecycle contracts.

## Implementation status

Stage 0 and Stage 1 are complete. Stage 1 added the memory metadata contract
without removing or rewriting Phase 2 records; later additive Phase 3 work has
advanced the schema to version 5.
Stages 2, 3, and 4 are complete: supported conversational proposals require
confirmation; hybrid local semantic retrieval,
sensitivity filtering, lifecycle operations, conflict tracking, temporal
recall, consolidation, and safe provenance explanations are implemented and
tested. See `04_PHASE_3_IMPLEMENTATION_GAP_AUDIT.md`.

Stages 5 and 6 are complete. The graph uses `WorldStore` as its sole canonical
entity/relationship authority, adds aliases and relationship evidence through
an additive schema-5 migration, and provides bounded facts to the existing
ContextAssembler and ReasoningEngine. It does not create a second orchestration
or authority path.

## Stage 0 — Freeze the inherited baseline

### Work

- Preserve the Phase 1/2 long-chat acceptance suite as a required regression.
- Record the full-suite baseline and currently optional live-provider tests.
- Inventory memory, knowledge, learning, context, and persistence APIs.
- Define performance and privacy measurements before adding semantic retrieval.

### Exit gate

- Existing automated suite passes with no new failures.
- Every Phase 2 carryover has an owner stage in the carryover register.
- No code capability is claimed merely because it appears in a roadmap.

## Stage 1 — Memory contracts and additive schema

### Work

- Define canonical memory types and lifecycle states.
- Add provenance, confidence, source kind, sensitivity, valid-from/valid-to,
  supersession, contradiction, and inference metadata.
- Define entity and relationship records without creating a second truth store.
- Design repeat-safe, backward-compatible migrations and rollback/restore tests.

### Exit gate

- Existing Phase 1/2 databases migrate without data loss.
- Restart, backup/restore, integrity, and foreign-key checks pass.
- Old lexical retrieval remains usable before embeddings are available.

## Stage 2 — Candidate extraction and confirmation policy

### Work

- Extract structured memory candidates from natural conversation.
- Separate statements, questions, action requests, corrections, and small talk.
- Normalize bounded typo/paraphrase variants without converting questions into
  save requests.
- Require confirmation according to data type, sensitivity, confidence, and
  user policy.
- Persist proposal state across the intended conversation boundary without
  leaking it into unrelated turns.

### Exit gate

- Sandy never says “saved” unless durable persistence succeeded.
- Questions never become facts merely because they match a phrase pattern.
- Rejection/cancellation leaves no durable fact.
- Sensitive or authority-like claims cannot become permissions.

## Stage 3 — Hybrid retrieval and semantic grounding

### Work

- Introduce an embedding-provider boundary and local index abstraction.
- Combine exact/lexical, structured, temporal, graph, and vector retrieval.
- Support deterministic fallback when embeddings are unavailable.
- Apply authorization, privacy, sensitivity, relevance, and token-budget filters
  before provider context is assembled.
- Record why each item was retrieved and the scores used for ranking.

### Exit gate

- Semantic paraphrases retrieve the right confirmed records.
- Exact identifiers and current-state facts are not displaced by fuzzy matches.
- No-result and ambiguous-result behavior remains honest.
- Index rebuild, restart, backup/restore, and stale-index recovery are tested.

## Stage 4 — Memory lifecycle and reconciliation

### Work

- Consolidate duplicates while preserving source evidence.
- Support correction, supersession, invalidation, conflict sets, staleness,
  decay, and revival.
- Distinguish current truth from historical records.
- Add temporal queries and a dedicated safe `explain_memory` boundary.
- Require confirmation or clarification when automated reconciliation is unsafe.

### Exit gate

- “Current,” “previous,” and “history” return different, correct views.
- Conflicts are surfaced or resolved by explicit policy, never silently hidden.
- Explanations include source, confirmation, confidence, and lifecycle state but
  not hidden chain-of-thought.

## Stage 5 — Personal knowledge graph

### Work

- Resolve people, projects, organizations, goals, decisions, preferences, and
  events into canonical entities.
- Add aliases, normalized names, spelling variants, and bounded coreference.
- Store typed relationships with provenance and temporal validity.
- Support graph questions such as friends, colleagues, project memberships,
  decision reasons, and related prior work.

### Exit gate

- “Who is Deepak?”, “What is my friend’s name?”, and “Which colleague works on
  Project Beta?” resolve through the same confirmed records.
- Similar names do not merge without sufficient evidence.
- Every relationship answer can identify its supporting source.

## Stage 6 — Context and reasoning integration

### Work

- Feed hybrid retrieval and graph results through the existing
  ContextAssembler and ReasoningEngine.
- Prioritize identity, current state, direct evidence, corrections, and recent
  confirmed facts over weak inference.
- Add knowledge-gap, ambiguity, and contradiction outputs.
- Deprecate the ContextService fallback only after all consumers use the
  assembler contract and regression tests prove equivalence.

### Exit gate

- No parallel orchestration path exists.
- Context remains bounded and inspectable.
- Model changes cannot alter durable state or authority without service gates.

## Stage 7 — Conversation quality and personal-history use

### Work

- Handle natural paraphrases, common misspellings, entity aliases, plural/list
  questions, and follow-up references.
- Generate deterministic summaries of confirmed personal knowledge.
- Use relevant history in conversation without over-sharing or fabricating.
- Ask concise clarification questions when intent or entity resolution is truly
  ambiguous.
- Qualify/correct historical relationships without silently rewriting their
  original source evidence; unsupported relationship statements must not fall
  through to an unrelated model answer.

### Exit gate

- The same fact is retrieved across the accepted paraphrase and typo matrix.
- Sandy does not repeatedly ask for confirmation after a fact is already saved.
- Open-chat model phrasing cannot override deterministic truth and safety paths.
- Temporal relationship corrections preserve audit history and never become a
  current-project claim without an explicit current-project proposal.

## Stage 8 — Reliability, security, and provider hardening

### Work

- Automate supported live-provider acceptance profiles with explicit skip/fail
  reporting.
- Verify memory/knowledge prompt-injection resistance.
- Verify custom executor restoration policy, request/correlation tracing, and
  mid-execution crash behavior or explicitly narrow the guarantee.
- Test data minimization, deletion/retention behavior, and cross-context leakage.
- Measure retrieval quality and latency against fixed evaluation sets.

### Exit gate

- Required provider profiles pass; unavailable optional profiles are visibly
  classified and never counted as passing.
- No memory, graph edge, embedding, or model response can create authority.
- Crash and restart tests leave no false action outcome or corrupt memory state.

## Stage 9 — Phase 3 acceptance and closure

### Work

- Run the complete acceptance matrix in `03_PHASE_3_ACCEPTANCE.md`.
- Run the full repository suite and isolated long-chat trails.
- Verify migration from a Phase 2 snapshot and backup/restore after migration.
- Reconcile every carryover item as closed, accepted limitation, or future.
- Publish final architecture, security, evaluation, and completion reports.

### Exit gate

- All mandatory acceptance criteria pass.
- Phase 1/2 regression baseline remains green.
- No unexplained blockers or silently skipped required tests remain.
- Phase 4 work has not been smuggled into Phase 3.
