# Phase 14 — Technical Design

## Proposed service boundary

```text
PermissionConsentService
  propose(request)
  record_user_decision(request_id, decision)
  request_platform_permission(request_id)
  reconcile(request_id)
```

The service calls existing Security and platform adapter interfaces. It does
not persist a second permission database. If durable evidence is required, it
uses existing persistence/audit services with an allowlisted schema.

## Platform adapter extension

Extend the existing adapter contract minimally:

```text
permission_status(capability, target) -> PlatformPermissionResult
request_permission(capability, target, usage_scope) -> PlatformPermissionResult
```

The adapter must reject unsupported capabilities and invalid targets before
calling native APIs. A `GRANTED` result must be freshly observed and bound to
the same target used for acquisition.

## macOS location design

- Package the helper with a stable identity and `Info.plist`.
- Use Core Location authorization APIs only after explicit consent.
- Keep accuracy approximate unless a separately approved policy requires more.
- Use one-shot `requestLocation()` with the existing bounded timeout.
- Map delegate results to the provider-neutral result model.
- Never treat `undetermined` as granted.

## Configuration and preferences

Permission preferences may express:

- ask every time;
- ask once for a bounded capability scope;
- preferred device/target;
- approved default duration within policy limits.

Preferences cannot override OS permission, Security restrictions, deployment
ceilings, revocation, or target availability. “Always allow” is never an
unbounded background permission.

## Failure handling

| Condition | Result | Acquisition allowed? |
|---|---|---:|
| Undetermined | Consent required | No |
| User declines | Declined | No |
| OS denies | Denied | No |
| OS restricts | Restricted | No |
| Provider unavailable | Unavailable | No |
| Request timeout | Failed/unknown | No |
| Permission revoked | Revoked/denied | No |
| Granted + Security/session approval | Granted | Yes, bounded |

## Observability

Operational records contain only allowlisted fields: request ID, capability,
target ID, decision/result code, timestamp, duration limit, and sanitized
provenance. They exclude coordinates, raw audio, screen content, credentials,
raw exceptions, and model output.
