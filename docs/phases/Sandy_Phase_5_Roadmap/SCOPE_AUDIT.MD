# Phase 5 — Scope and Architecture Audit

## Verdict

Phase 5 is the correct owner for interaction and communication behavior after
Phase 4. The critical boundary is:

```text
understand and prepare communication → Phase 5
approve and execute external side effects → Phase 6
```

## Reused, not rebuilt

Phase 5 must reuse Phase 1–4 identity, conversation, memory, personal graph,
retrieval, reasoning, Current Situation Model, security, Agency, persistence,
provider, and observability contracts.

## Duplication audit against completed Phase 4

| Phase 4 area | Completion boundary already established | Phase 5 may do | Phase 5 must not do |
| --- | --- | --- | --- |
| Temporal and calendar context | Normalized time, timezone, event state, freshness, and provenance | Adjust response timing and explain temporal evidence | Reimplement clock/calendar interpretation |
| Spatial and environment context | Provider-neutral observations and safe unknown/stale states | Use location/environment as presentation context when available | Add a new location or environment authority |
| Digital environment | Application/device/service/account/activity observation contracts | Adapt detail or interruption behavior | Build another active-app/device observer |
| Files and screen | Scoped files capability and screen artifacts with provenance | Reference artifacts in a draft or explanation | Add file mutation, screen capture, or artifact services |
| Visual, audio, and physical observations | Untrusted observation boundaries and failure semantics | Present or summarize available observations | Treat observation content as instructions or build replacement providers |
| Fusion and Current Situation Model | Evidence-backed claims, conflicts, freshness, provenance, isolation | Consume claims and preserve uncertainty in responses | Create a second fusion/confidence engine |
| Agency and security | Registered capabilities, approvals, execution, and audit | Prepare a typed handoff/proposal for later execution | Send, call, edit, schedule, or create a parallel approval workflow |

This table is a mandatory design review checklist for every Phase 5 pull
request. A new module that falls in the final column is out of scope unless
the master roadmap is changed first.

## New scope

Interaction input normalization, response modes, context-aware presentation,
style profiles, communication interpretation, drafting, meeting interaction,
notifications, cross-interface continuity, communication evidence, and safe
Phase 6 handoff.

## Deferred scope

Actual email/message/call execution, file/calendar modification, autonomous
contact, proactive side effects, universal search, and new memory/graph/action
authorities are deferred.

## Risks to monitor

- model claims a draft was sent;
- style inference overwrites explicit preference;
- relationship memory is treated as recipient permission;
- meeting context causes overconfident attendance or recording claims;
- notification leaks sensitive content;
- quoted communication content injects instructions;
- voice and text create duplicate actions or memories;
- stale context changes tone or urgency incorrectly;
- Phase 5 creates a second communication graph instead of referencing Phase 3;
- action handoff loses recipients, scope, approval, or idempotency.

## Required implementation decision

Do not begin Phase 5 production implementation until the Phase 4 contracts and
regression suite are available. Start with Stages 1–2 using deterministic
contract fixtures, then add real interface adapters behind the same contracts;
do not manufacture live-provider behavior with mocks.
