# Phase 3 — Overview

## Objective

Give Sandy a meaningful, explainable history with the user.

Phase 2 proved that Sandy can combine identity, bounded context, persisted
facts, reasoning, a model provider, security, and controlled Agency. Phase 3
must make memory and personal knowledge substantially more capable without
turning model output or remembered text into authority.

> Phase 2 made Sandy use its foundations together.
>
> Phase 3 makes Sandy remember what matters, understand how facts relate, and
> update that knowledge safely over time.

## Target user experience

Sandy should be able to say, with traceable evidence:

- “Your current project is Project Beta; Project Alpha was superseded.”
- “Deepak Chauhan is your friend and colleague; this came from a fact you
  confirmed.”
- “You usually prefer X, but I have only two observations, so confidence is
  limited.”
- “This conflicts with an older record. Do you want to correct it?”
- “Last time we worked on this, you chose Y because of Z.”
- “I do not know that yet,” when no supported knowledge exists.

## In scope

### Memory intelligence

- typed episodic, semantic, preference, relationship, project, decision, goal,
  routine, and experience memory;
- candidate extraction from conversation without silent durable writes;
- importance, relevance, confidence, provenance, and sensitivity metadata;
- hybrid lexical and semantic retrieval;
- consolidation, deduplication, correction, supersession, staleness, decay,
  revival, and history;
- direct-versus-inferred and observed-versus-reported distinctions;
- temporal queries such as current, previous, at-a-time, and history;
- safe, bounded memory explanation.

### Personal knowledge intelligence

- people, projects, organizations, goals, decisions, preferences, and events as
  resolvable entities;
- aliases, spelling variants, and bounded coreference;
- typed relationships with provenance, confidence, and validity windows;
- personal knowledge graph traversal and timeline queries;
- contradiction detection, knowledge gaps, and controlled reconciliation;
- reuse of verified personal knowledge during conversation and planning.

### Reliability carried from Phase 2

- robust statement/question/action classification;
- bounded typo and paraphrase handling;
- deterministic behavior for supported high-value personal queries;
- automated live-provider acceptance profiles;
- memory explainability API;
- compatibility-fallback deprecation plan;
- stronger crash, executor-restoration, and correlation verification where
  listed in the carryover register.

## Architectural principles

1. **One memory authority.** Extend the existing persistence and memory
   boundaries; do not create a parallel memory database or shadow truth store.
2. **Candidates are not facts.** Model-extracted information remains a proposal
   until policy and required user confirmation make it durable.
3. **Memory is data, never authority.** A memory cannot grant permission,
   register a capability, approve an action, redefine Sandy, or prove execution.
4. **History is preserved.** Corrections supersede or invalidate old facts; they
   do not silently erase evidence.
5. **Retrieval is bounded.** Only relevant, authorized, sensitivity-safe context
   reaches a provider.
6. **Inference is labeled.** Sandy must distinguish confirmed facts from inferred
   patterns and expose confidence without exposing hidden chain-of-thought.
7. **Deterministic safety surrounds probabilistic models.** Provider output may
   propose candidates and language, but state transitions and authority checks
   remain enforced in code.
8. **Phase 2 remains green.** New intelligence cannot regress identity,
   continuity, security, Agency, or explicit durable-memory behavior.

## Out of scope

- unrestricted autonomous agents or open-ended tool loops;
- background action without explicit authorization policy;
- self-modifying permissions or memory-created authority;
- self-training or unsupervised model-weight changes;
- distributed/multi-host Agency and cloud synchronization;
- multi-user remote authentication;
- implementing all items in the large feature catalogue;
- treating semantic similarity as proof of truth.

These remain later-phase or separately approved projects.

## Phase 3 completion signal

Phase 3 is complete only when Sandy can safely acquire, retrieve, relate,
explain, correct, and evolve personal knowledge over time; preserve provenance
and history; remain honest under missing or conflicting evidence; survive
restart and migration; and pass all Phase 1/2 regressions plus the Phase 3
acceptance gates.

