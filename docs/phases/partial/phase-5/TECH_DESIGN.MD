# Phase 5 Technical Design — Interaction & Communication

## Implementation objective

Build a provider-neutral interaction layer that converts text, voice,
notification, and quick-action input into a scoped response, draft, or Phase 6
action proposal. No Phase 5 component may execute an external side effect.

## Components

```text
InterfaceAdapter
  → InteractionNormalizer
  → IntentRouter
  → ContextStyleResolver
  → ConversationComposer
  → DraftService / NotificationPlanner
  → ActionProposalBridge
```

Use existing identity, conversation, ContextAssembler, MemoryStore, graph,
security, Agency, provider, and persistence services.

## Required data model

`InteractionRequest`: request ID, user/principal, conversation/session,
interface, locale, mode, content, received time, sensitivity, and scope.

`InteractionPlan`: intent, response mode, context IDs, style ID, audience,
uncertainty, risk, explanation, and side-effect flag.

`Draft`: draft ID, channel, recipients, subject, body, references,
placeholders, status, expiry, provenance, and approval requirement.

`StyleProfile`: explicit/inferred preference, value, source, confidence,
scope, created/updated time, confirmation state, and revocation state.

## Execution order

1. Implement schemas and validators.
2. Add deterministic text adapter and intent router.
3. Add response-mode policy and style resolver.
4. Add draft and notification planners.
5. Add voice/meeting fixtures.
6. Add Phase 6 proposal bridge without executor calls.
7. Add persistence, isolation, privacy, and provider tests.

## Agent constraints

Do not add a second graph, memory, context, approval, or executor service.
Never set `sent`, `delivered`, or `executed` in Phase 5. Every draft must be
idempotent and every personal claim must reference Phase 3 evidence.

## Required tests

Intent boundaries, ambiguous recipients, style confirmation/correction,
meeting context, quiet mode, sensitive notifications, quoted injection,
cross-interface continuity, stale context, draft restart, provider timeout,
privacy isolation, and no-false-send behavior.

## Definition of done

All schemas are validated, all statuses are persisted safely, Phase 6 handoff
is exact and side-effect-free, Phase 1–4 regression passes, and the manual
trail in `EXIT.MD` passes with recorded provider and scope evidence.
