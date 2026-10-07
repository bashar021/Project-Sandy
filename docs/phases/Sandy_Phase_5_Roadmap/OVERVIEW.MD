# Phase 5 — Interaction & Communication

## Status

**Phase:** 5  
**Depends on:** Phase 1, Phase 2, Phase 3, and the Phase 4 context contracts  
**Status:** Planned — documentation complete, implementation not started  
**Primary output:** Natural, context-aware, user-controlled interaction across supported interfaces

## 1. Purpose

Phase 5 makes Sandy natural to live with. Sandy should understand how the user
prefers to communicate, adapt its presentation to the current situation, and
help with communication without confusing drafting with sending.

Phase 5 is the interaction and communication layer. It is not the action layer.
External sending, calling, editing, scheduling, and other side effects belong
to Phase 6 and require registered capabilities and approval.

## 2. What Phase 5 inherits

Phase 5 reuses, without rebuilding:

- Phase 1 interfaces, persistence, identity, and capability contracts;
- Phase 2 conversation and provider orchestration;
- Phase 3 durable memory, personal graph, retrieval, relationship history,
  privacy, and explainability;
- Phase 4 Current Situation Model, context scope, freshness, and provenance;
- Phase 3 Agency/security boundaries for any action handoff.

## 3. What Phase 5 adds

- natural text and voice interaction contracts;
- voice/chat continuity;
- silent and discreet interaction;
- context-aware response style and information density;
- communication understanding and drafting;
- recipient and relationship-aware communication;
- notification and meeting interaction;
- conversation and communication history views;
- personal communication-style learning with explicit controls;
- clear handoff from preparation to Phase 6 execution.

## 4. What Phase 5 does not add

Phase 5 does not implement unrestricted email or messaging execution, phone
calling, autonomous communication, proactive external contact, file/calendar
actions, universal search, or new memory/graph/Agency systems.

## 5. User outcome

At the end of Phase 5, the user should be able to say:

> “Talk to me briefly because I am in a meeting, draft a professional reply in
> my preferred style, and explain what you prepared before anything is sent.”

Sandy should adapt its interaction while preserving identity, truthfulness,
privacy, user control, and action boundaries.
