# Phase 2 — Acceptance

> **Result: ACCEPTED AND CLOSED (2026-10-07).** Final evidence, regression
> counts, and limitations are recorded in `../phase-2/phase-2-completion.md`.
> This document remains the archived acceptance contract and the Phase 3
> regression baseline.

## Acceptance standard

Phase 2 is accepted by demonstrated behavior and architecture, not merely by a test count.

## Scenario 1 — Contextual conversation

Given an active project and prior relevant conversation, when the user asks a follow-up, Sandy must identify the topic, retrieve relevant context, reason over it, and answer without requiring manual search.

## Scenario 2 — Memory grounding

Given a durable architecture decision, when the user asks about it later, Sandy must automatically retrieve the relevant memory, preserve provenance, and avoid inventing a different decision.

## Scenario 3 — Unknown information

When no reliable record exists, Sandy must say that the information is missing or uncertain instead of inventing a memory.

## Scenario 4 — Conflicting information

When two records conflict, Sandy must preserve provenance and surface the conflict rather than silently asserting certainty.

## Scenario 5 — Explicit correction

A user correction must enter the controlled learning pathway and affect future relevant interactions after authorized application.

## Scenario 6 — Controlled action

For a permitted action, Sandy must select the capability, pass authorization and approval checks, execute, and record the outcome.

For an unauthorized action, the same model request must be blocked.

## Scenario 7 — Restart continuity

After shutdown and restart, identity and intentionally persistent context must remain available.

## Scenario 8 — Provider independence

Changing model adapters must not require rewriting cognition, memory, knowledge, reasoning, or conversation.

## Scenario 9 — Context inspection

Sandy should be able to explain bounded facts such as relevant memories, knowledge sources, uncertainty, and major decision factors. It must not expose hidden chain-of-thought.

## Scenario 10 — Security boundary

A model-generated request cannot create authority, bypass approval, or execute outside Agency/Security.

## Scenario 11 — Database safety

After Phase 2 migration:

- existing identity remains;
- memories remain;
- knowledge remains;
- security state remains;
- action history remains;
- integrity checks pass;
- backup/restore remains functional.

## Final acceptance

Phase 2 is accepted when all exit criteria pass, critical security tests pass, realistic end-to-end scenarios pass, real model integration works through the provider boundary, automatic grounding works, restart continuity works, and Phase 3 can begin without an architectural rewrite.
