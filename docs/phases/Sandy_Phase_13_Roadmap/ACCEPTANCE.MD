# Phase 13 — Multi-Device Acceptance

**Status:** Planned — not implemented and not owner-approved.

| Area | Required evidence | Initial status |
| --- | --- | --- |
| Device identity | Stable identity, registration, restart continuity, spoof rejection | `NOT_TESTED` |
| Pairing and credentials | Explicit pairing, rotation, expiry, suspension, revocation | `NOT_TESTED` |
| Transport | Authentication, versioning, expiry, replay rejection, compatibility failure | `NOT_TESTED` |
| Capability negotiation | Versioned profile, permissions, availability, resource limits | `NOT_TESTED` |
| Target selection | Exact device/sensor binding and no silent substitution | `NOT_TESTED` |
| Remote session | Local deadline, cancellation, idempotency, unknown-effect handling | `NOT_TESTED` |
| Offline behavior | Safe allowlist and reconnection reconciliation | `NOT_TESTED` |
| Artifact lifecycle | Integrity, provenance, transfer, retention, deletion evidence | `NOT_TESTED` |
| Response routing | Originating device, destination, and privacy classification | `NOT_TESTED` |
| Platform adapters | Per-platform permission, lifecycle, resource, and live acceptance | `EXTERNALLY_DEFERRED` |
| Authority migration | Separate implementation and owner gate | `NOT_AUTHORIZED` |

## Mandatory failure scenarios

- authority unavailable;
- target device unavailable;
- microphone disconnected;
- permission revoked during capture;
- duplicate, expired, or replayed command;
- protocol incompatibility;
- stale or revoked device credential;
- cancellation uncertainty;
- transfer interruption;
- deletion verification failure;
- stale runtime commit attempt;
- companion attempted unauthorized mutation.

No transport acknowledgement may be used as proof of physical success.

## Acceptance rule

Every platform/capability combination requires deterministic tests, live-device
evidence where applicable, owner authorization for sensitive tests, and a
production-eligibility decision. Missing hardware or providers are deferred or
blocked, never passed.
