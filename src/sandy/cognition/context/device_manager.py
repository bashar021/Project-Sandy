"""Shared Slice 3 device inventory, selection, and preference lifecycle.

The manager owns no OS access and no authorization authority. It consumes a
PlatformAdapter snapshot, rejects stale selections, and delegates permission
decisions to the existing Slice 2 service before a session is started.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from threading import RLock
from typing import Any, Callable

from src.sandy.cognition.context.devices import (
    AdapterResult,
    AdapterResultStatus,
    DeviceChangeEvent,
    DeviceSelectionPolicy,
    DeviceType,
    PlatformAdapter,
    select_devices,
)
from src.sandy.infrastructure.persistence import SandyState
from src.sandy.security.authorization import SecurityService


PREFERENCES_KEY = "phase4.device.preferences.v1"


@dataclass(frozen=True)
class DevicePreference:
    device_type: DeviceType
    device_ids: tuple[str, ...]
    revision: int


class DeviceInventoryService:
    """Deterministic inventory snapshots and hot-plug event fan-out."""

    def __init__(self, adapter: PlatformAdapter) -> None:
        self.adapter = adapter
        self._lock = RLock()
        self._events: list[DeviceChangeEvent] = []
        self._listeners: list[Callable[[DeviceChangeEvent], None]] = []
        subscribe = getattr(adapter, "subscribe_inventory_events", None)
        if subscribe is not None:
            subscribe(self._receive_event)

    def snapshot(self, device_type: DeviceType) -> AdapterResult:
        return self.adapter.discover(device_type)

    def select(self, policy: DeviceSelectionPolicy) -> AdapterResult:
        snapshot = self.snapshot(policy.device_type)
        if snapshot.status != AdapterResultStatus.OK:
            return snapshot
        return select_devices(
            snapshot.devices,
            policy,
            inventory_revision=snapshot.inventory_revision,
        )

    def events(self) -> tuple[DeviceChangeEvent, ...]:
        with self._lock:
            return tuple(self._events)

    def subscribe(self, listener: Callable[[DeviceChangeEvent], None]) -> None:
        with self._lock:
            self._listeners.append(listener)

    def _receive_event(self, event: DeviceChangeEvent) -> None:
        with self._lock:
            self._events.append(event)
            listeners = tuple(self._listeners)
        for listener in listeners:
            listener(event)


class DevicePreferenceStore:
    """Migration-free preferred-device settings using existing persistence."""

    def __init__(self, state: SandyState, security: SecurityService) -> None:
        self.state = state
        self.security = security

    def _load(self) -> dict[str, Any]:
        raw = self.state.get(PREFERENCES_KEY)
        if raw is None:
            return {"version": "phase4-device-preferences.v1", "revision": 0, "items": {}}
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("device preferences are corrupt") from exc
        if value.get("version") != "phase4-device-preferences.v1" or not isinstance(value.get("items"), dict):
            raise ValueError("device preferences have an unsupported format")
        return value

    def get(self, device_type: DeviceType) -> DevicePreference | None:
        value = self._load()
        raw = value["items"].get(device_type.value)
        if raw is None:
            return None
        return DevicePreference(device_type, tuple(raw["device_ids"]), int(raw["revision"]))

    def set(
        self,
        actor_principal_id: str,
        device_type: DeviceType,
        device_ids: tuple[str, ...],
        *,
        expected_revision: int | None = None,
    ) -> DevicePreference:
        # A preferred device is personal configuration, not permission-policy
        # authority.  It cannot broaden a capture policy or select an
        # unavailable device, so authenticate it through the existing narrow
        # configuration resource rather than inventing a Security type.
        decision = self.security.authorize(actor_principal_id, "update", "configuration")
        if not decision.allowed:
            raise PermissionError("device preference change is not authorized")
        if len(set(device_ids)) != len(device_ids):
            raise ValueError("device preference identifiers must be unique")
        with self.state.transaction() as connection:
            row = connection.fetch_one("SELECT value FROM system_state WHERE key = ?", (PREFERENCES_KEY,))
            value = self._load() if row is not None else {"version": "phase4-device-preferences.v1", "revision": 0, "items": {}}
            revision = int(value["revision"])
            if expected_revision is not None and revision != expected_revision:
                raise ValueError("device preferences changed since they were read")
            next_revision = revision + 1
            value["revision"] = next_revision
            value["items"][device_type.value] = {"device_ids": list(device_ids), "revision": next_revision}
            connection.execute(
                "INSERT INTO system_state (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (PREFERENCES_KEY, json.dumps(value, sort_keys=True, separators=(",", ":"))),
            )
        self.security.record_event(
            "security_policy_changed",
            reason="authenticated device preference updated",
            principal_id=actor_principal_id,
            operation="update",
            resource="configuration",
            decision="device_preference",
        )
        return DevicePreference(device_type, device_ids, next_revision)
