# Phase 5 — Interaction & Communication

## Status

**Phase:** 5  
**Depends on:** Phase 1, Phase 2, Phase 3, and the Phase 4 context contracts  
**Status:** Conditionally closed — repository implementation and automated acceptance complete; live provider/Ollama closure gates remain open
**Primary output:** Natural, context-aware, user-controlled interaction across supported interfaces

Phase 4 is currently `IMPLEMENTATION PARTIAL / FINAL ACCEPTANCE DEFERRED`.
Phase 5 may continue against the verified Phase 4 contracts and safe
unknown/unavailable states, but it must not depend on or claim unverified live
screen, microphone, location, vision, or physical-provider evidence. The
deferred Phase 4 register remains authoritative.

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

### Explicit Phase 1–4 non-duplication register

The following capabilities are complete foundations or established contracts
from earlier phases. Phase 5 may consume them, adapt their presentation, or
create a reference to their evidence, but must not implement a replacement:

| Existing capability | Phase 5 treatment | Prohibited duplicate |
| --- | --- | --- |
| Identity, session, conversation scope, and persistence | Reuse existing authorities | A second identity, session, or conversation store |
| Durable memory, personal graph, retrieval, and relationship history | Read through existing services and preserve provenance | A communication-specific memory or people graph |
| Current Situation Model, temporal/spatial/digital observations, freshness, and fusion | Consume current context and expose uncertainty | A second context engine, freshness model, or fusion engine |
| Calendar, filesystem, screen, visual, audio, and physical observation contracts | Use existing capability/provider boundaries | New calendar, files, screen, audio, or vision providers in Phase 5 |
| Security policy, capability registry, Agency proposals, approvals, executor, and audit | Produce safe preparation/handoff records only | A second approval or execution path |
| Model/provider routing, retries, failure handling, and runtime metadata | Use existing provider orchestration | A Phase 5-only model client or fake live provider |

If a Phase 5 feature needs data not exposed by these contracts, the first
choice is to extend the existing contract compatibly. Creating a new authority
requires an explicit architecture decision and is not part of normal Phase 5
implementation.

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
