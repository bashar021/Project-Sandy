# Phase 5 Implementation Handoff

Read the global implementation standard and all files in this directory before
coding. Phase 5 currently owns the rows with `primary_phase=5` in the feature
traceability CSV; review `family-inferred` rows before Stage 1.

## Build sequence and deliverables

1. Contracts: InteractionRequest, InteractionPlan, Draft, StyleProfile.
2. Deterministic text/interface fixtures and normalization.
3. Intent and response-mode policy with reasons.
4. Context/style resolution using Phase 3/4 authorities.
5. Draft, meeting, notification, and continuity services.
6. Side-effect-free Phase 6 proposal bridge.
7. Persistence, privacy, provider, and end-to-end hardening.

Each stage requires unit, integration, persistence, security, and manual
evidence. Never report a draft as sent. Acceptance must cover every Phase 5
feature family: interfaces, communication, meeting behavior, style/personality,
notification, continuity, and accessibility/discreet interaction.
