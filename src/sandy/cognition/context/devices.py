"""Platform-neutral Phase 4 device, permission, and capture contracts.

This module contains data contracts and deterministic selection rules only. It
does not import an operating-system API, authorize through a second security
engine, or persist sensor history. Platform adapters report capabilities and
OS state; Sandy Security remains the authorization authority.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from typing import Any, Callable, Protocol
from uuid import uuid4


class DeviceError(ValueError):
    """Raised for invalid device, policy, or session data."""


class DeviceType(StrEnum):
    DISPLAY = "display"
    MICROPHONE = "microphone"
    CAMERA = "camera"
    LOCATION_PROVIDER = "location_provider"
    SENSOR = "sensor"


class DeviceAvailability(StrEnum):
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


class DeviceHealth(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class DeviceEventType(StrEnum):
    CONNECTED = "device_connected"
    DISCONNECTED = "device_disconnected"
    AVAILABLE = "device_available"
    UNAVAILABLE = "device_unavailable"
    HEALTH_CHANGED = "device_health_changed"
    CAPABILITIES_CHANGED = "device_capabilities_changed"
    INVENTORY_REFRESHED = "inventory_refreshed"


class OSAuthorizationState(StrEnum):
    GRANTED = "granted"
    DENIED = "denied"
    RESTRICTED = "restricted"
    UNDETERMINED = "undetermined"
    UNAVAILABLE = "unavailable"


class PermissionDecision(StrEnum):
    ALLOW = "allow"
    ASK = "ask"
    DENY = "deny"


class CaptureSessionState(StrEnum):
    CREATED = "created"
    AUTHORIZING = "authorizing"
    READY = "ready"
    STARTING = "starting"
    ACTIVE = "active"
    STOPPING = "stopping"
    STOPPED = "stopped"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"
    DENIED = "denied"
    FAILED = "failed"
    TERMINATION_UNCONFIRMED = "termination_unconfirmed"


class AdapterResultStatus(StrEnum):
    OK = "ok"
    ASK_REQUIRED = "ask_required"
    UNAVAILABLE = "unavailable"
    DENIED = "denied"
    UNSUPPORTED = "unsupported"
    INVALID = "invalid"
    FAILED = "failed"
    # Backward-compatible values: Slice 1 callers used OK/ASK_REQUIRED/
    # UNAVAILABLE while Slice 3 gives those outcomes clearer names.
    SELECTED = "ok"
    SELECTION_REQUIRED = "ask_required"
    NO_COMPATIBLE_DEVICE = "unavailable"
    DEVICE_UNAVAILABLE = "device_unavailable"
    DEVICE_DISCONNECTED = "device_disconnected"
    DEVICE_UNHEALTHY = "device_unhealthy"
    STALE_INVENTORY = "stale_inventory"
    INVALID_SELECTION = "ask_required"


def _utc(value: datetime | None = None) -> datetime:
    current = value or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise DeviceError("timestamps must include a timezone")
    return current.astimezone(timezone.utc)


def _iso(value: datetime | None = None) -> str:
    return _utc(value).isoformat()


def _nonempty(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DeviceError(f"{label} must be non-empty")
    return value.strip()


@dataclass(frozen=True)
class DeviceDescriptor:
    """A discovered device; identifiers are opaque and platform-scoped."""

    device_id: str
    device_type: DeviceType
    provider_id: str
    capabilities: tuple[str, ...] = ()
    availability: DeviceAvailability = DeviceAvailability.CONNECTED
    properties: dict[str, Any] = field(default_factory=dict)
    preferred: bool = False
    display_name: str | None = None
    transport_type: str | None = None
    health: DeviceHealth = DeviceHealth.HEALTHY
    inventory_revision: int = 0

    def __post_init__(self) -> None:
        _nonempty(self.device_id, "device_id")
        _nonempty(self.provider_id, "provider_id")
        if not isinstance(self.device_type, DeviceType):
            raise DeviceError("device_type must be a DeviceType")
        if any(not isinstance(item, str) or not item.strip() for item in self.capabilities):
            raise DeviceError("capabilities must contain non-empty strings")
        if self.inventory_revision < 0:
            raise DeviceError("inventory_revision cannot be negative")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self) | {
            "device_type": self.device_type.value,
            "availability": self.availability.value,
            "health": self.health.value,
        }


@dataclass(frozen=True)
class DeviceSelectionPolicy:
    device_type: DeviceType
    preferred_device_id: str | None = None
    requested_device_ids: tuple[str, ...] = ()
    mode: str = "preferred_then_ask"
    allow_multiple: bool = False
    preferred_device_ids: tuple[str, ...] = ()
    expected_inventory_revision: int | None = None
    allow_single_default: bool = True

    def __post_init__(self) -> None:
        if self.mode != "preferred_then_ask":
            raise DeviceError("only preferred_then_ask selection is supported")
        if self.preferred_device_id is not None:
            _nonempty(self.preferred_device_id, "preferred_device_id")
        if self.preferred_device_ids and self.preferred_device_id is not None:
            raise DeviceError("use preferred_device_id or preferred_device_ids, not both")
        if len(set(self.preferred_device_ids)) != len(self.preferred_device_ids):
            raise DeviceError("preferred device identifiers must be unique")
        if len(set(self.requested_device_ids)) != len(self.requested_device_ids):
            raise DeviceError("requested device identifiers must be unique")
        if not self.allow_multiple and len(self.requested_device_ids) > 1:
            raise DeviceError("multiple devices require allow_multiple")
        if self.expected_inventory_revision is not None and self.expected_inventory_revision < 0:
            raise DeviceError("expected_inventory_revision cannot be negative")


@dataclass(frozen=True)
class PermissionPolicy:
    """Policy input only; it cannot grant OS or Sandy Security permission."""

    capability: str
    default_decision: PermissionDecision = PermissionDecision.ASK
    purpose: str = ""
    requested_scope: str = ""
    duration_seconds: int = 300
    deployment_ceiling: PermissionDecision = PermissionDecision.ASK
    policy_version: str = "phase4-permission.v1"
    allowed_device_ids: tuple[str, ...] = ()
    max_observation_age_seconds: int | None = None
    retention_seconds: int | None = None
    user_editable: bool = True
    revision: int = 0

    def __post_init__(self) -> None:
        _nonempty(self.capability, "capability")
        if self.duration_seconds <= 0:
            raise DeviceError("duration_seconds must be positive")
        if any(not isinstance(item, str) or not item.strip() for item in self.allowed_device_ids):
            raise DeviceError("allowed_device_ids must contain non-empty strings")
        if self.max_observation_age_seconds is not None and self.max_observation_age_seconds <= 0:
            raise DeviceError("max_observation_age_seconds must be positive")
        if self.retention_seconds is not None and self.retention_seconds <= 0:
            raise DeviceError("retention_seconds must be positive")
        if self.revision < 0:
            raise DeviceError("revision cannot be negative")


@dataclass(frozen=True)
class EffectivePermissionDecision:
    decision: PermissionDecision
    principal_id: str
    capability: str
    purpose: str
    requested_scope: str
    device_ids: tuple[str, ...]
    os_authorization: OSAuthorizationState
    security_authorized: bool
    policy_version: str
    reason: str
    expires_at: str | None = None
    provenance: tuple[str, ...] = ()
    policy_revision: int = 0

    def __post_init__(self) -> None:
        _nonempty(self.principal_id, "principal_id")
        _nonempty(self.capability, "capability")
        if self.decision == PermissionDecision.ALLOW and (
            not self.security_authorized or self.os_authorization != OSAuthorizationState.GRANTED
        ):
            raise DeviceError("allow requires Sandy authorization and granted OS authorization")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self) | {
            "decision": self.decision.value,
            "os_authorization": self.os_authorization.value,
        }


@dataclass(frozen=True)
class CaptureSession:
    session_id: str
    principal_id: str
    capability: str
    purpose: str
    device_ids: tuple[str, ...]
    authorization_reference: str
    started_at: str
    expires_at: str
    state: CaptureSessionState
    termination_reason: str | None = None
    simulated: bool = False
    conversation_id: str | None = None
    mode: str = "observation"
    policy_revision: int = 0
    inventory_revision: int | None = None
    cancellation_reference: str | None = None

    def __post_init__(self) -> None:
        _nonempty(self.session_id, "session_id")
        _nonempty(self.principal_id, "principal_id")
        _nonempty(self.capability, "capability")
        _nonempty(self.authorization_reference, "authorization_reference")
        if not self.device_ids:
            raise DeviceError("capture session requires a selected device")
        _utc(datetime.fromisoformat(self.started_at))
        _utc(datetime.fromisoformat(self.expires_at))


@dataclass(frozen=True)
class SensorObservation:
    observation_id: str
    capability: str
    source_reference: str
    device_id: str
    observed_at: str
    value: Any = None
    data_reference: str | None = None
    quality: float | None = None
    provenance: dict[str, Any] = field(default_factory=dict)
    expires_at: str | None = None
    simulated: bool = False
    trust: str = "untrusted"

    def __post_init__(self) -> None:
        for value, label in (
            (self.observation_id, "observation_id"),
            (self.capability, "capability"),
            (self.source_reference, "source_reference"),
            (self.device_id, "device_id"),
        ):
            _nonempty(value, label)
        _utc(datetime.fromisoformat(self.observed_at))
        if self.quality is not None and not 0 <= self.quality <= 1:
            raise DeviceError("quality must be between 0 and 1")
        if self.trust != "untrusted":
            raise DeviceError("sensor observations must remain untrusted")
        if self.simulated and self.provenance.get("mode") != "simulated":
            raise DeviceError("simulated observations require simulated provenance")

    def is_fresh(self, now: datetime | None = None) -> bool:
        current = _utc(now)
        if self.expires_at is not None and current >= _utc(datetime.fromisoformat(self.expires_at)):
            return False
        return _utc(datetime.fromisoformat(self.observed_at)) <= current


@dataclass(frozen=True)
class AdapterResult:
    status: AdapterResultStatus
    reason: str
    devices: tuple[DeviceDescriptor, ...] = ()
    session: CaptureSession | None = None
    observation: SensorObservation | None = None
    inventory_revision: int | None = None
    event_type: DeviceEventType | None = None


@dataclass(frozen=True)
class DeviceChangeEvent:
    event_type: DeviceEventType
    device: DeviceDescriptor | None
    inventory_revision: int
    reason: str


class PlatformAdapter(Protocol):
    platform_id: str

    def discover(self, device_type: DeviceType) -> AdapterResult: ...
    def os_authorization(self, capability: str, device_ids: tuple[str, ...]) -> OSAuthorizationState: ...
    def start_capture(self, decision: EffectivePermissionDecision, policy: DeviceSelectionPolicy, *, now: datetime | None = None) -> AdapterResult: ...
    def stop_capture(self, session_id: str, *, reason: str = "stopped") -> AdapterResult: ...


def select_devices(
    devices: tuple[DeviceDescriptor, ...] | list[DeviceDescriptor],
    policy: DeviceSelectionPolicy,
    *,
    inventory_revision: int | None = None,
) -> AdapterResult:
    """Select exact devices; never silently substitutes a sensitive device."""

    if (
        inventory_revision is not None
        and policy.expected_inventory_revision is not None
        and inventory_revision != policy.expected_inventory_revision
    ):
        return AdapterResult(AdapterResultStatus.STALE_INVENTORY, "device inventory changed; selection must be refreshed", inventory_revision=inventory_revision)
    available = tuple(
        item for item in devices
        if item.device_type == policy.device_type
        and item.availability == DeviceAvailability.CONNECTED
        and item.health == DeviceHealth.HEALTHY
    )
    by_id = {item.device_id: item for item in available}
    requested = policy.requested_device_ids
    preferred_ids = policy.preferred_device_ids or ((policy.preferred_device_id,) if policy.preferred_device_id else ())
    if requested:
        if any(device_id not in by_id for device_id in requested):
            return AdapterResult(AdapterResultStatus.INVALID_SELECTION, "an explicitly requested device is unavailable", inventory_revision=inventory_revision)
        return AdapterResult(AdapterResultStatus.SELECTED, "explicit devices selected", tuple(by_id[item] for item in requested), inventory_revision=inventory_revision)
    if preferred_ids:
        if any(device_id not in by_id for device_id in preferred_ids):
            raw_by_id = {item.device_id: item for item in devices if item.device_type == policy.device_type}
            if any(raw_by_id.get(device_id, None) is not None and raw_by_id[device_id].health != DeviceHealth.HEALTHY for device_id in preferred_ids):
                return AdapterResult(AdapterResultStatus.DEVICE_UNHEALTHY, "preferred device is unhealthy", inventory_revision=inventory_revision)
            if any(raw_by_id.get(device_id, None) is not None and raw_by_id[device_id].availability == DeviceAvailability.DISCONNECTED for device_id in preferred_ids):
                return AdapterResult(AdapterResultStatus.DEVICE_DISCONNECTED, "preferred device is disconnected", inventory_revision=inventory_revision)
            return AdapterResult(AdapterResultStatus.SELECTION_REQUIRED, "preferred device is unavailable; user selection is required", inventory_revision=inventory_revision)
        return AdapterResult(AdapterResultStatus.SELECTED, "preferred devices selected", tuple(by_id[item] for item in preferred_ids), inventory_revision=inventory_revision)
    if len(available) == 1:
        if policy.allow_single_default:
            return AdapterResult(AdapterResultStatus.SELECTED, "only compatible device selected", available, inventory_revision=inventory_revision)
        return AdapterResult(AdapterResultStatus.SELECTION_REQUIRED, "explicit selection is required", available, inventory_revision=inventory_revision)
    if len(available) > 1:
        return AdapterResult(AdapterResultStatus.SELECTION_REQUIRED, "multiple compatible devices require user selection", inventory_revision=inventory_revision)
    matching = tuple(item for item in devices if item.device_type == policy.device_type)
    if any(item.health != DeviceHealth.HEALTHY for item in matching):
        return AdapterResult(AdapterResultStatus.DEVICE_UNHEALTHY, "compatible device is unhealthy", inventory_revision=inventory_revision)
    if any(item.availability == DeviceAvailability.DISCONNECTED for item in matching):
        return AdapterResult(AdapterResultStatus.DEVICE_DISCONNECTED, "compatible device is disconnected", inventory_revision=inventory_revision)
    return AdapterResult(AdapterResultStatus.NO_COMPATIBLE_DEVICE, "no compatible device is available", inventory_revision=inventory_revision)


def effective_permission(
    policy: PermissionPolicy,
    *,
    principal_id: str,
    requested_scope: str,
    device_ids: tuple[str, ...],
    os_authorization: OSAuthorizationState,
    security_authorized: bool,
    settings_decision: PermissionDecision | None = None,
    now: datetime | None = None,
) -> EffectivePermissionDecision:
    """Compose policy inputs without becoming a permission authority."""

    requested = settings_decision or policy.default_decision
    provenance = ["deployment_policy", "configuration_default", "security", "os_authorization"]
    if settings_decision is not None:
        provenance.insert(1, "authenticated_settings_override")

    # Hard gates are evaluated before editable policy. An OS denial or Sandy
    # Security denial can never be converted into allow by configuration.
    if os_authorization != OSAuthorizationState.GRANTED:
        requested = PermissionDecision.DENY
        reason = f"OS authorization is {os_authorization.value}"
    elif not security_authorized:
        requested = PermissionDecision.DENY
        reason = "Sandy Security denied the capability"
    elif policy.deployment_ceiling == PermissionDecision.DENY:
        requested = PermissionDecision.DENY
        reason = "deployment policy denies sensitive acquisition"
    elif requested == PermissionDecision.ALLOW and policy.deployment_ceiling == PermissionDecision.ASK:
        requested = PermissionDecision.ASK
        reason = "deployment policy requires asking before acquisition"
    elif requested == PermissionDecision.DENY:
        reason = "permission policy denies the capability"
    elif requested == PermissionDecision.ASK:
        reason = "permission policy requires user confirmation"
    else:
        reason = "effective policy allows bounded acquisition"

    if requested == PermissionDecision.ALLOW and policy.allowed_device_ids:
        if not device_ids or any(device_id not in policy.allowed_device_ids for device_id in device_ids):
            requested = PermissionDecision.DENY
            reason = "requested device is outside the policy scope"
            provenance.append("device_scope")
    expires = (
        _iso(_utc(now) + timedelta(seconds=policy.duration_seconds))
        if requested == PermissionDecision.ALLOW
        else None
    )
    return EffectivePermissionDecision(
        decision=requested,
        principal_id=principal_id,
        capability=policy.capability,
        purpose=policy.purpose,
        requested_scope=requested_scope,
        device_ids=device_ids,
        os_authorization=os_authorization,
        security_authorized=security_authorized,
        policy_version=policy.policy_version,
        reason=reason,
        expires_at=expires,
        provenance=tuple(provenance),
        policy_revision=policy.revision,
    )
