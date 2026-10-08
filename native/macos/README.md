# Sandy macOS Sensor Helper

## Identity and packaging

`SandySensorHelper.swift` is a supervised, narrow child helper for the Sandy
Python runtime. The development build is an unsigned local executable produced
with `swiftc`; no signing identity or global privacy database modification is
invented by the repository.

For distribution, package the helper inside the Sandy application bundle and
sign the bundle and helper with the deployment signing identity. The helper
must run under the same user session as Sandy and must not be installed as a
privileged service or launch daemon.

The required privacy usage descriptions are provided as a template in
`Info.plist.template`. The release packaging process must merge them into the
actual application/helper bundle and verify the bundle identity before live
acceptance.

## Protocol

Communication is one request per supervised stdin/stdout JSON-lines process:

```json
{
  "version": 1,
  "request_id": "helper-request-...",
  "operation": "discover | permission_status | request_permission | start | stop | cancel",
  "capability": "screen.capture | audio.capture | location.observe",
  "authorization_reference": "Slice-4-session-reference",
  "device_ids": ["opaque-device-id"],
  "duration_seconds": 5,
  "target": {}
}
```

`start`, `stop`, and `cancel` require a session-bound authorization reference.
The helper validates capability, device list, and duration bounds. It has no
network listener, shell execution, arbitrary filesystem API, or independent
permission authority.

Responses are typed as `ok`, `granted`, `denied`, `restricted`,
`undetermined`, `unknown`, `unavailable`, `unsupported`, `failed`, or
`pending`. Sandy remains responsible for deciding whether an operation is
authorized.

## Build validation

Use an isolated module cache in the development environment:

```bash
mkdir -p /private/tmp/sandy-slice5-module-cache /private/tmp/sandy-slice5-build
CLANG_MODULE_CACHE_PATH=/private/tmp/sandy-slice5-module-cache \
swiftc native/macos/SandySensorHelper.swift \
  -o /private/tmp/sandy-slice5-build/SandySensorHelper \
  -framework AVFoundation \
  -framework CoreGraphics \
  -framework CoreLocation \
  -framework Foundation
```

This validates compilation only. It does not request a permission or capture
data.

## Live-test boundary

The repository does not invoke `start` for screen, microphone, or location in
automated tests. Each live capability requires separate user approval, a
verified application identity, a selected target/device, a bounded duration,
and a documented retention/deletion plan.
