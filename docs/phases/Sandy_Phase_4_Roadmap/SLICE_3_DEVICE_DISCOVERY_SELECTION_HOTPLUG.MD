# Sandy Phase 4 — Slice 3: Dynamic Device Discovery, Selection, and Hot-Plug

## Status

Implemented with simulated adapters only on 2026-10-08.

No macOS, Windows, Linux, mobile, Bluetooth, USB, or other native API was
accessed. No real permission prompt, capture, provider, migration, or Phase 6
behavior was added.

## Reused architecture

- Slice 1 contracts in `src/sandy/cognition/context/devices.py`.
- Slice 1 `FakePlatformAdapter` as the only simulator.
- Slice 2 `PermissionPolicyService` and existing `SecurityService`.
- Existing `SandyState.system_state` for preference persistence; no migration.
- Existing `CaptureSession` lifecycle and untrusted observation boundary.

## Implemented behavior

### Inventory and identity

`DeviceDescriptor` now supports opaque platform-scoped identity, display name,
transport type, health, capabilities, and inventory revision. Discovery returns
a deterministic snapshot and revision. Device metadata remains descriptive data;
it cannot grant permission or create an action.

`DeviceInventoryService` provides a shared snapshot/selection boundary and
typed event fan-out. It does not become a second device history system.

### Selection

`preferred_then_ask` now supports one preferred device or an explicit preferred
device set. A missing, disconnected, unhealthy, or incompatible preferred
device returns a selection/failure result and never silently substitutes a
Bluetooth, USB, virtual, or recently connected device.

Explicit display sets retain the exact requested order and membership. A
single-device default remains available for backward-compatible Slice 1 calls;
callers can set `allow_single_default=False` to require explicit selection.

Selections may carry `expected_inventory_revision`. If the inventory changed
between prompt and use, the selection returns `STALE_INVENTORY` and must be
refreshed. The adapter rechecks the current inventory before starting a
session.

### Hot-plug and health lifecycle

The fake adapter supports typed events:

- connected;
- disconnected;
- available/unavailable;
- health changed;
- capabilities changed;
- inventory refreshed.

Inventory revisions increase on changes. Disconnect, failure, unhealthy state,
or loss of a required capability interrupts affected active sessions. Unrelated
sessions remain untouched. Reconnection only updates inventory; it never
restarts an interrupted session or expands its authorized scope.

### Preferred-device settings

`DevicePreferenceStore` persists only opaque preferred device references and
revision metadata through `system_state`. Changes use existing Security
authorization and audit events. A preference remains a preference: it does not
authorize capture, does not silently resolve stale IDs, and is not overwritten
when a device disconnects.

## Verification

Focused tests:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q \
  tests/unit/test_phase4_device_contracts.py \
  tests/unit/test_phase4_permission_settings.py \
  tests/unit/test_phase4_device_discovery.py
```

Expected result: all focused tests pass. Coverage includes zero/one/multiple
devices, preferred selection, explicit selection, multiple displays, stale
inventory, Bluetooth/USB-style transport metadata, disconnect/reconnect,
health and capability changes, typed events, session interruption, permission
denial, preference persistence, and platform-import isolation.

Full regression:

```bash
PYTHONPATH=src:. ./.venv/bin/pytest -q
```

All hardware behavior in these tests is simulated and explicitly marked as
simulated/untrusted. Passing these tests is not evidence of real-device or OS
permission acceptance.

## Slice 4 readiness

The repository is ready for Slice 4's bounded acquisition integration: a future
service can use the inventory revision and selected device set, then evaluate
the Slice 2 effective permission immediately before acquisition. Slice 3 does
not itself perform acquisition integration, request permissions, or add a real
platform adapter.
