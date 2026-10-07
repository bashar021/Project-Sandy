# Phase 2 — Intelligence & Context

> **Status: COMPLETE — CLOSED AND ARCHIVED (2026-10-07).**
>
> Final evidence and accepted limitations are recorded in
> `../phase-2/phase-2-completion.md`. Phase 3 planning is in
> `../Sandy_Phase_3_Roadmap/`.

## Objective

Transform Sandy from a persistent system with strong foundations into a system that can **intelligently use those foundations together during real interaction**.

Phase 1 built identity, persistence, conversation, memory, knowledge, context/world model, reasoning, goals, planning, personality, agency, learning, perception, security, and infrastructure.

Phase 2 connects those parts into one controlled intelligence pipeline.

> **Phase 1: Sandy has the foundations.**
>
> **Phase 2: Sandy uses the foundations together intelligently.**
>
> **Phase 3: Sandy develops sophisticated personal memory and knowledge intelligence.**

## Scope

Phase 2 covers:

- real model/provider integration;
- intelligence orchestration;
- context assembly and prioritization;
- automatic use of existing memory;
- automatic use of existing knowledge;
- evidence-grounded reasoning;
- intelligent multi-turn conversation;
- explicit-learning integration;
- controlled intelligent tool/action selection;
- observability and evaluation.

Phase 2 does not attempt unrestricted autonomy, self-modification, swarm behavior, advanced memory consolidation/decay/revival, full personal knowledge-graph intelligence, or distributed execution.

## Central pipeline

```text
User
  ↓
Interface
  ↓
Perception
  ↓
Conversation
  ↓
Intelligence Orchestrator
  ↓
Context Assembly
  ├─ Identity
  ├─ Current/recent conversation
  ├─ Situation/world
  ├─ Relevant memory
  ├─ Relevant knowledge
  ├─ Goals/plans
  ├─ Personality/preferences
  └─ Relationship/capability constraints
  ↓
Reasoning
  ├─ evidence
  ├─ assumptions
  ├─ uncertainty
  ├─ contradictions
  └─ missing information
  ↓
Model Interface
  ↓
Model Provider
  ↓
Validated Result
  ├──────────────→ Response
  └→ Agency → Security → Action → Outcome
                         ↓
                      Learning
```

## Architectural principle

The model is a **replaceable provider**, not Sandy itself.

Memory, knowledge, reasoning, personality, goals, agency, and security remain separate authorities. The orchestrator coordinates them; it does not replace them.

## Phase 2 end-state — achieved

Sandy should be able to answer a question by understanding the current request, automatically retrieving relevant persistent information, assembling bounded context, reasoning over evidence, using a real model, and producing a grounded response.

For action requests, the path must remain:

```text
request → context → reasoning → capability → security → approval if required → action → outcome
```

This is the architecture closed at Phase 2 and protected as the Phase 3
regression baseline.
