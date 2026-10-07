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
fixtures, then add real interface/provider adapters behind the same contracts.
