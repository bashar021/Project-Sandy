# Future Workstream — Multi-Device Sandy and Remote Capability Orchestration

**Status:** Long-term architecture master plan for Phase 13; implementation not started.

**Phase owner:** `docs/phases/Sandy_Phase_13_Roadmap/`

**Purpose:** Extend Sandy from a local authority with local capabilities into
one trusted assistant that can operate across registered desktops, laptops,
phones, tablets, smartwatches, Bluetooth peripherals, and future device types.

## Dependencies

- Phase 4 provider and observation contracts;
- Phase 5 interaction and response routing;
- Phase 6 Security, Agency, idempotency, and recovery;
- Phase 6A local voice and sensor foundation;
- Stage F operational, backup, and restart guarantees.

## Scope

1. Device identity and trusted registration.
2. Cryptographic pairing and credential lifecycle.
3. Suspension, revocation, and recovery.
4. Authenticated device transport.
5. Versioned capability negotiation.
6. Device-specific sensor and microphone selection.
7. Cross-device bounded capture sessions.
8. Durable remote command identity and deduplication.
9. Target-local consent and OS permission enforcement.
10. Offline-device behavior and reconciliation.
11. Cross-device response routing.
12. Artifact transfer, retention, deletion, and provenance.
13. Concurrency and resource arbitration.
14. Companion applications and platform adapters.
15. Secure remote-network access.
16. Platform-specific acceptance.
17. Future authority migration as a separately gated capability.

## Exclusions

- independent Agency authorities per device;
- silent microphone or sensor substitution;
- unrestricted background capture;
- universal platform capability promises;
- automatic authority migration in the first release;
- automatic Agency replay or compensation;
- production deployment without separate authorization.

## Workstreams

### MD-1 — Device identity, registration, and trust

Implement stable device/installation identity, pairing, credentials, aliases,
revocation, suspension, and recovery.

### MD-2 — Transport and protocol

Implement authenticated envelopes, version negotiation, expiry, replay
rejection, message identity, and safe compatibility failure.

### MD-3 — Capability advertisement and target resolution

Advertise versioned capabilities, permissions, devices, sensors, lifecycle
constraints, and resource limits. Resolve “this device”, aliases, and explicit
targets without silently substituting.

### MD-4 — Remote sessions and idempotency

Implement bounded remote capture sessions, target-local deadlines, cancellation,
durable command identity, deduplication, reconciliation, and unknown-effect
handling.

### MD-5 — Artifact and response routing

Implement privacy-aware artifact transfer, retention, deletion verification,
source provenance, response destination, and cross-device privacy policy.

### MD-6 — Platform adapters and companion applications

Add platform-specific adapters only where the platform can satisfy its privacy,
permission, lifecycle, and background-execution requirements.

### MD-7 — Authority migration, future only

Design and separately gate durable state transfer, exclusive ownership,
generation fencing, and concurrent-authority prevention.

## Acceptance boundary

Each platform and capability requires separate deterministic, live-device,
owner-authorization, and production-eligibility evidence. A transport
acknowledgement is not proof of physical effect. Unsupported or unavailable
platform behavior must remain explicit.
