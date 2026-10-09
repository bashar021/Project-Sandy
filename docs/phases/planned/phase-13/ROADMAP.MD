# Phase 13 — Multi-Device Sandy and Remote Capability Orchestration

**Status:** Planned — implementation not started

**Purpose:** Deliver the long-term multi-device architecture as a dedicated
phase after the existing Phase 7–12 intelligence and governance phases.

**Authoritative architecture:**
`docs/requirements/evolution/multi-device/`

**Detailed capability register:**
`docs/requirements/evolution/MULTI_DEVICE_CAPABILITY_EVOLUTION_REGISTER.MD`

## Dependency boundary

Phase 13 depends on:

- Phase 4 observation/provider contracts;
- Phase 5 interaction and response routing;
- Phase 6 Security, Agency, idempotency, and recovery;
- Phase 6A local voice and sensor foundation;
- Phase 7–12 reasoning, research, life, professional, multi-agent, and unified governance contracts.

Phase 13 does not reopen completed phases or create parallel authorities.

## Stages

1. Device identity, trusted registration, and credential lifecycle.
2. Pairing, suspension, revocation, and recovery.
3. Authenticated transport and protocol version negotiation.
4. Versioned capability advertisement and exact target resolution.
5. Device-specific sensor and microphone selection.
6. Remote bounded capture sessions and target-local consent.
7. Durable command identity, deduplication, expiry, cancellation, and recovery.
8. Offline companion behavior and reconnection reconciliation.
9. Artifact transfer, retention, deletion, provenance, and response routing.
10. Platform adapters and companion applications.
11. Resource arbitration, concurrency, and privacy enforcement.
12. Authority migration as a separately gated sub-capability.

## Explicit exclusions

Phase 13 does not promise identical capability support on every platform,
unrestricted background recording, silent sensor substitution, automatic
authority migration, automatic Agency replay, or production deployment without
separate acceptance and authorization.

## Exit output

Sandy can operate as one trusted assistant across accepted devices with exact
target binding, bounded local sessions, device-local permission enforcement,
cross-device provenance, offline safety, recovery, and human control.
