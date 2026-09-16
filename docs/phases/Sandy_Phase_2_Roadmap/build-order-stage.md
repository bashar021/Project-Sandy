# Phase 2 — Build Order & Stages

## Build principle

Build the intelligence spine before advanced intelligence features. Keep the repository runnable after every stage.

```text
1. Real Model Provider Foundation
        ↓
2. Intelligence Orchestration
        ↓
3. Context Assembly
        ↓
4. Memory & Knowledge Grounding
        ↓
5. Reasoning + Model Integration
        ↓
6. Intelligent Conversation
        ↓
7. Learning Integration
        ↓
8. Controlled Agency Intelligence
        ↓
9. Evaluation, Security Hardening & Closure
```

## Stage 1 — Real Model Provider Foundation

Build the provider-neutral model boundary.

Target area:

```text
src/sandy/providers/models/
├── interface.py
├── messages.py
├── responses.py
├── configuration.py
└── providers/
```

Responsibilities:

- normalized model requests/responses;
- provider selection;
- configuration;
- timeouts and failures;
- usage metadata;
- context/token budgeting;
- safe observability.

Exit: a real model can be called through Sandy without cognition importing a vendor SDK directly.

## Stage 2 — Intelligence Orchestration

Create one authoritative intelligent interaction path.

Possible area:

```text
src/sandy/cognition/orchestration/
```

Responsibilities:

- receive normalized interaction;
- request context;
- request reasoning;
- call model;
- validate result;
- route response/action;
- record diagnostics.

Exit: normal intelligent interaction follows one controlled pipeline.

## Stage 3 — Context Assembly

Turn the Phase 1 context foundation into an active ContextPackage.

Sources:

- identity;
- current/recent conversation;
- situation/world;
- memory;
- knowledge;
- goals/plans;
- personality/preferences;
- relationships;
- capability/security constraints.

Every selected item should preserve source/provenance and an inclusion reason.

Exit: Sandy can explain what context was included and why.

## Stage 4 — Memory & Knowledge Grounding

Automatically retrieve relevant existing memory and knowledge.

```text
request
 ↓
retrieval query
 ↓
MemoryStore / KnowledgeStore
 ↓
relevance filtering
 ↓
ContextPackage
```

This stage does **not** implement Phase 3's advanced memory lifecycle.

No consolidation engine, decay/revival system, full knowledge graph, or knowledge compounding.

Exit: relevant stored information is used without `/search`.

## Stage 5 — Reasoning + Model Integration

Connect:

```text
ContextPackage
 ↓
ReasoningRequest
 ↓
evidence / assumptions / uncertainty /
contradictions / missing information
 ↓
Model request
 ↓
normalized response
```

Exit: Sandy does not turn missing or conflicting information into false certainty.

## Stage 6 — Intelligent Conversation

Support:

- follow-up references;
- topic continuity;
- topic changes;
- clarification;
- grounded responses;
- conversation summaries;
- fresh-process continuation.

Exit: a restarted Sandy can continue a relevant prior discussion coherently.

## Stage 7 — Learning Integration

Connect explicit corrections to future behavior.

```text
correction
 ↓
LearningSignal
 ↓
review/acceptance
 ↓
authorized application
 ↓
memory/knowledge
 ↓
future context
```

The model cannot directly change security or trusted runtime state.

Exit: accepted corrections affect later relevant interactions and remain traceable.

## Stage 8 — Controlled Agency Intelligence

Allow the intelligent layer to select/propose actions while preserving Phase 1 boundaries.

```text
request
 ↓
reasoning
 ↓
capability selection
 ↓
authorization
 ↓
approval if required
 ↓
action
 ↓
outcome
```

Exit: authorized tools work; unauthorized requests remain blocked.

## Stage 9 — Evaluation, Security Hardening & Closure

Run:

- unit tests;
- integration tests;
- security tests;
- persistence tests;
- end-to-end tests;
- retrieval/grounding evaluation;
- multi-turn evaluation;
- restart evaluation;
- model/provider evaluation;
- action-boundary evaluation.

Phase 2 closes only after realistic end-to-end scenarios pass and the final architecture matches the implementation.
