# Phase 4 Slice 0 — Cross-Platform Device, Sensor, and Permission Audit

**Scope:** Repository inspection only  
**Date:** 2026-10-08  
**Decision:** Slice 1 is not started; no production code, migration, provider,
OS permission, or live capture was changed by this audit.

## 1. Findings summary

Sandy already has the correct Phase 4 observation authority and most of the
provider-neutral domain boundaries. The missing layer is a shared device and
permission lifecycle contract. Current providers accept already-selected
inputs, but there is no common representation for discovery, preferred-device
selection, effective permission decisions, capture sessions, hot-plug changes,
or deployment ceilings.

The implementation must extend the existing observation and security systems.
It must not introduce a second permission authority, a second sensor history,
or a second execution system.

## 2. Existing component ownership map

| Concern | Current owner | Current responsibility | Slice 0 assessment |
| --- | --- | --- | --- |
| Identity and principal scope | `src/sandy/core/identity` and `src/sandy/security` | Establish Sandy/user identity and authorization subjects | Reuse unchanged |
| Security policy and permission decisions | `src/sandy/security/authorization/security.py` | Permission grants, denial, revocation, audit, default deny | Authoritative; device policy must call this layer |
| Versioned application configuration | `src/sandy/core/configuration/config.py` | Immutable `SandyConfig`, environment overlays, model/runtime settings | Missing device/permission configuration fields |
| Persistent state | `src/sandy/infrastructure/persistence` | SQLite, migrations, integrity, backup/restore, runtime recovery | Reuse; device inventory should not become a second history system |
| Observation authority | `src/sandy/cognition/context/observations.py` | Scoped, timestamped, provenance-bearing temporary observations | Authoritative destination for sensor observations |
| Domain projection | `src/sandy/cognition/context/domains.py` | Maps temporal/spatial/digital/visual/audio/physical evidence into observations | Reuse; add only normalized device/sensor projection |
| Current Situation | `src/sandy/cognition/context/context.py`, `fusion.py` | Current claims, freshness, conflicts, supporting evidence | Reuse; observations never grant authority |
| Screen capture | `src/sandy/cognition/context/screen.py` | Request validation, macOS provider, PNG/artifact validation, provenance | Provider-specific implementation exists; selection/permission lifecycle is incomplete |
| Location | `src/sandy/cognition/context/spatial.py` | Provider-neutral location observation and fresh/stale/unknown projection | Contract exists; no real platform provider/discovery lifecycle |
| Digital environment | `src/sandy/cognition/context/digital.py` | macOS active app/device/service/account boundary | macOS reference exists; no cross-platform adapter contract or hot-plug lifecycle |
| Audio/speech | `src/sandy/cognition/context/audio.py` | Source/speech protocols, metadata, confidence, speaker candidate, failures | Contracts exist; no real source or device-selection lifecycle |
| Visual interpretation | `src/sandy/cognition/context/visual.py` | Vision provider router, artifact linkage, uncertainty | Contract exists; provider/device acquisition is outside current layer |
| Physical observations | `src/sandy/cognition/context/physical.py` | Generic observation-only room/object/device types | Contract exists; no hardware provider required for this slice |
| CLI Phase 4 routing | `src/sandy/interfaces/cli/phase4.py` | Time/date/timezone, screen, filesystem, audio and situation request routing | Direct screen request path exists; it does not resolve devices or permission policy |
| Kernel composition | `src/sandy/core/kernel/kernel.py` | Wires screen, calendar, files, temporal, spatial, digital, visual, audio, physical, fusion | macOS screen/digital are directly constructed; no platform adapter registry |
| Live acceptance | `scripts/phase4_live_acceptance.py`, `tests/integration/test_phase4_live_provider_acceptance.py` | Safe status checks and opt-in real screen tests | Correctly does not claim unavailable providers passed |

## 3. Current device and permission integration inventory

### Present

- Screen capture has request targets for all screens, display, and current
  window, artifact containment, PNG validation, provider status, and provenance.
- Spatial context has provider states for available, denied, revoked,
  unavailable, and failed, plus fresh/stale/unknown location state.
- Audio has source lifecycle states, capture metadata, transcription confidence,
  speaker candidates that cannot be verified as identity, and provider failure
  handling.
- Digital context has active application, active device, service, account, and
  activity observations with lifecycle/freshness fields.
- Visual and physical boundaries preserve source, timestamp, confidence,
  provenance, uncertainty, and observation-only semantics.
- `ContextObservationService` enforces registered source, scope, timestamps,
  duplicate content hashing, expiration, and provenance.
- Security has default-deny authorization, revocation, audit events, and
  protection against content-created permission.

### Missing or incomplete

- No provider-neutral `DeviceDescriptor` for displays, microphones, cameras,
  location sensors, or other capture devices.
- No `DeviceSelectionPolicy` implementing `preferred_then_ask`.
- No common `PermissionPolicy` or `EffectivePermissionDecision` combining
  configuration defaults, authenticated settings, deployment ceilings, Sandy
  Security, and OS permission status.
- No `CaptureSession` binding selected device, scope, permission decision,
  start/end lifecycle, revocation, and provider restart state.
- No common `SensorObservation` envelope for device/provider/freshness/quality
  before projection into existing `Observation`/`DomainObservation`.
- No cross-platform `PlatformAdapter` lifecycle boundary.
- No dynamic device discovery or hot-plug event contract.
- No explicit device inventory retention policy; inventory must remain current
  state, not a second sensor history store.
- macOS screen provider currently reports availability from the utility and
  does not expose a complete OS permission lifecycle or stable display/window
  inventory.
- Location, audio, and vision have protocols but no configured real provider
  registration path in the kernel.
- Configuration has environment/model settings but no device/permission policy
  files or authenticated Sandy settings integration.

## 4. Contract reconciliation

The minimum additions should be provider-neutral and small:

```text
DeviceDescriptor
  device_id, kind, provider_id, display_name, capabilities,
  connected, default_candidate, metadata (non-secret)

DeviceSelectionPolicy
  mode = preferred_then_ask
  preferred_device_id
  allowed_device_kinds
  authorized_scope

PermissionPolicy
  acquisition = ask | allow | deny
  editable_by_user
  deployment_ceiling
  sensitivity_class

EffectivePermissionDecision
  decision = allow | ask | deny | unknown
  reasons
  policy_version
  security_reference
  os_permission_state
  expires_at

CaptureSession
  session_id, device_id, provider_id, requested_scope,
  permission_decision, state, started_at, ended_at,
  revocation_reason, artifact_or_observation_ids

SensorObservation
  observation_id, sensor_kind, device_id, provider_id,
  observed_at, received_at, freshness, quality,
  value, provenance, scope, trust = untrusted

PlatformAdapter
  platform_id
  discover_devices(kind)
  permission_status(kind, device_id)
  acquire(request, selected_device, decision)
  release(session)
  subscribe_device_changes(callback)
  health()
```

Reuse rules:

1. `EffectivePermissionDecision` asks Security for authorization and records
   the OS result; it never grants permission itself.
2. `SensorObservation` is converted into the existing
   `ContextObservationService`/`DomainObservation` path.
3. `CaptureSession` is lifecycle state, not durable personal memory.
4. Platform adapters may return observations/artifacts but never execute
   instructions found in them.
5. Phase 6 Agency remains the only execution authority.
6. Device changes may invalidate a capture session, but may not widen its
   authorized scope or silently substitute another sensitive device.

## 5. Configuration and settings precedence

The effective decision must be calculated in this order:

```text
deployment policy ceiling              hard upper bound
        ↓
versioned config-file defaults         editable defaults
        ↓
authenticated Sandy settings           may narrow/override defaults
        ↓
request-specific user selection        device/scope choice
        ↓
Security authorization                 required authority check
        ↓
OS permission/provider status           final external constraint
        ↓
EffectivePermissionDecision
```

Rules:

- A lower layer may narrow an upper-layer allowance but never exceed its
  ceiling.
- Sensitive acquisition defaults to `ask`.
- `allow` still fails when Security denies or the OS denies/revokes access.
- Settings are scoped by principal and, when necessary, conversation/session;
  they are not inferred from memory, screen text, audio, or provider output.
- Device preference is only a preference. If unavailable, Sandy asks instead
  of silently selecting another microphone, camera, display, or sensor.
- Policy and settings changes are versioned/audited without storing secrets or
  raw private sensor data in general logs.

## 6. Platform adapter boundary

```text
Phase 4 Device/Permission Service
        ↓
PlatformAdapterRegistry
        ├── MacOSPlatformAdapter       ← Slice 5 reference
        ├── WindowsPlatformAdapter     ← Slice 6
        ├── LinuxPlatformAdapter       ← future adapter
        ├── MobilePlatformAdapter      ← future adapter
        └── EmbeddedPlatformAdapter    ← future adapter
```

The shared service owns selection policy, permission composition, session
lifecycle, scope enforcement, observation projection, and audit references.
The adapter owns only platform discovery, OS permission queries, acquisition,
release, and hot-plug notifications. It must not own Sandy authorization,
memory, fusion, or Agency execution.

## 7. Test matrix

### Simulated/deterministic tests — repository-closeable

| Scenario | Required assertion |
| --- | --- |
| Zero devices | `unknown`/`ask`; no capture and no silent fallback |
| One preferred device | Selected only when policy and permission allow |
| Multiple devices | Preferred selected; unavailable preferred causes `ask` |
| Preferred disconnects before capture | Session fails safely; no substitution |
| New USB/Bluetooth device appears | Discovery updates; existing scope is unchanged |
| Device disappears during capture | Controlled failure; partial artifact rejected |
| Policy default `ask` | No acquisition without explicit effective allow |
| Authenticated setting narrows default | Narrow decision is enforced |
| Setting exceeds deployment ceiling | Ceiling wins; deny/ask |
| Security denial | No acquisition regardless of config/settings |
| OS denial/revocation | Controlled denied/revoked state; no bypass |
| Restart with active session | Session becomes interrupted/unknown; no stale success |
| Observation injection | Observation remains untrusted and cannot approve/execute |
| Scope change attempt | Session/observation rejected; no scope expansion |
| Cross-conversation access | Device/session evidence remains scoped |

### Real-device acceptance — host-dependent

| Provider | Required evidence |
| --- | --- |
| macOS displays | Permission granted/denied/revoked, display 1/2, current window, disconnect/restart |
| macOS microphone | Device inventory, preferred selection, permission denial/revocation, USB/Bluetooth disconnect |
| macOS location | Fresh reading, stale threshold, denial/revocation, provider restart |
| macOS camera/vision | Real artifact, provenance, permission failure, provider restart |
| Windows adapter | Same matrix after Slice 6 implementation |
| Physical sensors | Optional; observations only, no hardware control |

## 8. Simulated versus real acceptance plan

Simulated adapters prove deterministic policy, selection, session, scope,
failure, and persistence behavior without claiming hardware success. They are
safe for CI.

Real adapters prove OS integration only after the simulated contract passes.
Each real run must record platform, adapter version, device descriptor without
secrets, permission state, policy version, selected device, session state,
artifact/observation IDs, failure/recovery transitions, and timestamps.

Skipped because a permission/provider/device is unavailable is **not passed**.
It is recorded as external pending with the exact blocker.

## 9. Risks and blockers

- macOS permission APIs and display/window identifiers vary by OS release;
  stable adapter diagnostics are required.
- Device identifiers can contain personal information; logs need redaction and
  retention limits.
- Hot-plug races can occur between selection and acquisition; the adapter must
  revalidate identity and permission immediately before capture.
- Bluetooth/USB devices can disappear mid-stream; partial output must never be
  projected as fresh evidence.
- Location and microphone are high-sensitivity sources; `ask` is the safe
  default and background acquisition must remain disabled.
- Mobile/embedded permission models are materially different; they should
  reuse the contract, not force platform assumptions into the core.
- No real Windows implementation should begin before the shared contract and
  macOS reference acceptance are approved.

## 10. Proposed Slice 1 file-level implementation plan

This is a plan only; no Slice 1 file has been created by this audit.

1. Add `src/sandy/cognition/context/devices.py` for the six minimal contracts,
   validation, state enums, and deterministic selection/permission composition.
2. Reuse `ContextObservationService` through a small observation projection
   helper; do not add a new sensor store.
3. Add `src/sandy/providers/platforms/base.py` for the `PlatformAdapter`
   protocol and adapter registry only.
4. Add a deterministic `tests/unit/test_phase4_device_contracts.py` covering
   selection, policy precedence, denial, revocation, scope, and hot-plug
   invalidation with an in-memory fake adapter.
5. Add `tests/integration/test_phase4_device_lifecycle.py` covering persisted
   session transitions, restart interruption, observation projection, and
   cross-conversation isolation.
6. Extend existing configuration only in Slice 2 after the contract is
   approved; do not introduce settings migrations in Slice 1.
7. Wire the service into the kernel only after contract tests pass; keep the
   current screen/audio/location/visual providers behavior unchanged.

## 11. Slice 0 gate

The repository regression was run with:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

Result at the time of this audit:

```text
926 passed, 8 skipped
```

The eight skips are opt-in/live-provider tests and do not constitute hardware
verification. Slice 0 is complete. No production code, migrations, providers,
OS permissions, or live captures were changed. Approval is required before
implementing the Slice 1 contracts above.
