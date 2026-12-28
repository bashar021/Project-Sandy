# Sandy Phase 4 — Slice 2: Permission Configuration and Settings

## Status

Implemented and regression-tested on 2026-10-08.

This slice implements the platform-neutral policy/settings boundary only. It
does not request OS permissions, discover real devices, perform live capture,
add a provider, or change Phase 6 execution authority.

## Ownership

| Concern | Owner |
|---|---|
| Versioned defaults and validation | `PermissionConfig` in `src/sandy/cognition/context/permission_settings.py` |
| Authenticated editable overrides | `PermissionPolicyService` + `PermissionSettingsStore` |
| Durable settings storage | Existing `system_state` key/value service; no migration |
| Authorization and audit | Existing `SecurityService` |
| OS authorization | Existing/future `PlatformAdapter`; never this slice |
| Device/session contracts | Slice 1 `devices.py` and platform adapter |
| Runtime wiring | `SandyKernel.permission_policy` |

## Configuration

The optional environment setting `SANDY_PERMISSION_POLICY_FILE` points to a
versioned JSON file. The file supplies defaults and ceilings only. Example:

```json
{
  "version": "phase4-permission-config.v1",
  "policies": {
    "display.capture": {
      "decision": "ask",
      "purpose": "screen observation",
      "scope": "display-1",
      "duration_seconds": 300,
      "deployment_ceiling": "ask",
      "allowed_device_ids": ["display-1"],
      "max_observation_age_seconds": 60,
      "retention_seconds": 3600,
      "user_editable": true
    }
  }
}
```

Supported decisions are `allow`, `ask`, and `deny`. Missing or unknown
capabilities fail closed as `deny`. A setting cannot elevate above the
deployment ceiling or expand a device scope.

## Deterministic precedence

For every effective decision, the service evaluates:

1. OS authorization denial/restriction/unavailability.
2. Sandy Security authorization.
3. Deployment ceiling.
4. Authenticated settings override.
5. Versioned configuration default.
6. Missing or malformed data fails closed.

`ask` is never treated as `allow`, even when the OS currently reports
`granted`. An `allow` decision requires both Sandy authorization and OS
authorization `granted`.

## Settings lifecycle

Only the existing Security authority may change settings. The service records
the change through the existing append-only security audit chain, persists a
monotonic revision in `system_state`, and supports optimistic revision checks.
Reset removes the override and returns evaluation to configuration defaults.
Malformed persisted JSON, unsupported versions, stale revisions, unauthorized
actors, and out-of-scope devices are rejected safely.

Changing a policy invalidates matching active Slice 1 sessions. A new setting
does not widen an already-running session, and no setting is treated as a
permanent record of OS permission.

## Verification

Focused acceptance:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_phase4_permission_settings.py \
  tests/unit/test_phase4_device_contracts.py
```

Expected result: all tests pass. The focused tests cover:

- version validation and unknown-capability denial;
- `ask` semantics;
- OS and Sandy Security hard gates;
- deployment ceiling enforcement;
- authenticated system-only changes;
- device-scope enforcement;
- revision conflict and reset;
- restart persistence;
- corrupt override fail-closed behavior;
- append-only security audit compatibility;
- active-session invalidation;
- Slice 1 regression compatibility.

Full repository regression:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

The implementation must not be described as real-device acceptance. Live OS
permission, discovery, hot-plug, and capture acceptance remain separate gates
for the later platform-adapter slices.
