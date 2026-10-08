"""Phase 4 Slice 2 permission policy and authenticated-settings integration.

This module composes configuration defaults and authenticated Sandy settings; it
does not grant OS permission and it does not replace ``SecurityService``.  A
missing, malformed, or unauthorized setting fails closed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.sandy.cognition.context.devices import (
    CaptureSession,
    EffectivePermissionDecision,
    OSAuthorizationState,
    PermissionDecision,
    PermissionPolicy,
    PlatformAdapter,
    effective_permission,
)
from src.sandy.infrastructure.persistence import SandyState
from src.sandy.security.authorization import SecurityService


SETTINGS_KEY = "phase4.permission.settings.v1"
CONFIG_VERSION = "phase4-permission-config.v1"


class PermissionSettingsError(ValueError):
    """Raised when permission settings are invalid or cannot be authorized."""


class PermissionRevisionConflict(PermissionSettingsError):
    """Raised when a stale settings writer would overwrite a newer revision."""


def _text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PermissionSettingsError(f"{label} must be a non-empty string")
    return value.strip()


def _decision(value: Any, label: str = "decision") -> PermissionDecision:
    try:
        return PermissionDecision(str(value).strip().lower())
    except ValueError as exc:
        raise PermissionSettingsError(f"{label} must be allow, ask, or deny") from exc


@dataclass(frozen=True)
class PermissionConfig:
    """Validated, versioned permission defaults loaded from application config."""

    version: str = CONFIG_VERSION
    policies: dict[str, PermissionPolicy] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.version != CONFIG_VERSION:
            raise PermissionSettingsError(f"unsupported permission config version: {self.version}")
        for capability, policy in self.policies.items():
            if capability != policy.capability:
                raise PermissionSettingsError("policy key does not match capability")

    @classmethod
    def from_mapping(cls, raw: dict[str, Any]) -> "PermissionConfig":
        if not isinstance(raw, dict):
            raise PermissionSettingsError("permission config must be an object")
        version = raw.get("version", CONFIG_VERSION)
        if version != CONFIG_VERSION:
            raise PermissionSettingsError(f"unsupported permission config version: {version}")
        raw_policies = raw.get("policies", raw.get("defaults", {}))
        if not isinstance(raw_policies, dict):
            raise PermissionSettingsError("permission config policies must be an object")
        policies: dict[str, PermissionPolicy] = {}
        for capability, value in raw_policies.items():
            capability = _text(capability, "capability")
            if not isinstance(value, dict):
                raise PermissionSettingsError(f"policy for {capability} must be an object")
            try:
                policies[capability] = PermissionPolicy(
                    capability=capability,
                    default_decision=_decision(value.get("decision", value.get("default_decision", "ask"))),
                    purpose=str(value.get("purpose", "")).strip(),
                    requested_scope=str(value.get("scope", value.get("requested_scope", ""))).strip(),
                    duration_seconds=int(value.get("duration_seconds", 300)),
                    deployment_ceiling=_decision(value.get("deployment_ceiling", "ask"), "deployment_ceiling"),
                    policy_version=str(value.get("policy_version", CONFIG_VERSION)),
                    allowed_device_ids=tuple(str(item) for item in value.get("allowed_device_ids", ())),
                    max_observation_age_seconds=(
                        int(value["max_observation_age_seconds"])
                        if value.get("max_observation_age_seconds") is not None
                        else None
                    ),
                    retention_seconds=(
                        int(value["retention_seconds"])
                        if value.get("retention_seconds") is not None
                        else None
                    ),
                    user_editable=bool(value.get("user_editable", True)),
                    revision=int(value.get("revision", 0)),
                )
            except (TypeError, ValueError) as exc:
                raise PermissionSettingsError(f"invalid policy for {capability}") from exc
        return cls(version=version, policies=policies)

    @classmethod
    def from_json_file(cls, path: Path) -> "PermissionConfig":
        try:
            with Path(path).open("r", encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            raise PermissionSettingsError("permission config could not be read safely") from exc
        return cls.from_mapping(raw)

    def policy_for(self, capability: str) -> PermissionPolicy:
        policy = self.policies.get(capability)
        if policy is None:
            # Unknown capabilities fail closed; they are never implicitly ASK
            # or ALLOW because a caller typed a new capability string.
            return PermissionPolicy(
                capability=capability,
                default_decision=PermissionDecision.DENY,
                deployment_ceiling=PermissionDecision.DENY,
                policy_version=self.version,
                user_editable=False,
            )
        return policy


@dataclass(frozen=True)
class PermissionOverride:
    principal_id: str
    capability: str
    decision: PermissionDecision
    requested_scope: str = ""
    device_ids: tuple[str, ...] = ()
    revision: int = 0

    def __post_init__(self) -> None:
        _text(self.principal_id, "principal_id")
        _text(self.capability, "capability")
        if self.revision < 1:
            raise PermissionSettingsError("override revision must be positive")

    def key(self) -> str:
        return "|".join((self.principal_id, self.capability, self.requested_scope))

    def to_dict(self) -> dict[str, Any]:
        return {
            "principal_id": self.principal_id,
            "capability": self.capability,
            "decision": self.decision.value,
            "requested_scope": self.requested_scope,
            "device_ids": list(self.device_ids),
            "revision": self.revision,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "PermissionOverride":
        if not isinstance(raw, dict):
            raise PermissionSettingsError("permission override must be an object")
        return cls(
            principal_id=_text(raw.get("principal_id"), "principal_id"),
            capability=_text(raw.get("capability"), "capability"),
            decision=_decision(raw.get("decision")),
            requested_scope=str(raw.get("requested_scope", "")),
            device_ids=tuple(str(item) for item in raw.get("device_ids", ())),
            revision=int(raw.get("revision", 0)),
        )


class PermissionSettingsStore:
    """Migration-free durable storage using the existing system_state service."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def _load(self) -> dict[str, Any]:
        raw = self.state.get(SETTINGS_KEY)
        if raw is None:
            return {"version": CONFIG_VERSION, "revision": 0, "overrides": {}}
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise PermissionSettingsError("persisted permission settings are corrupt") from exc
        if not isinstance(value, dict) or value.get("version") != CONFIG_VERSION:
            raise PermissionSettingsError("persisted permission settings have an unsupported version")
        if not isinstance(value.get("overrides", {}), dict):
            raise PermissionSettingsError("persisted permission overrides are invalid")
        return value

    def list_overrides(self) -> tuple[PermissionOverride, ...]:
        value = self._load()
        return tuple(PermissionOverride.from_dict(item) for item in value.get("overrides", {}).values())

    def revision(self) -> int:
        return int(self._load().get("revision", 0))

    def find(self, principal_id: str, capability: str, requested_scope: str) -> PermissionOverride | None:
        value = self._load()
        raw = value.get("overrides", {}).get("|".join((principal_id, capability, requested_scope)))
        return PermissionOverride.from_dict(raw) if raw is not None else None

    def upsert(self, override: PermissionOverride, *, expected_revision: int | None = None) -> int:
        with self.state.transaction() as connection:
            row = connection.fetch_one("SELECT value FROM system_state WHERE key = ?", (SETTINGS_KEY,))
            if row is None:
                current: dict[str, Any] = {"version": CONFIG_VERSION, "revision": 0, "overrides": {}}
            else:
                try:
                    current = json.loads(row[0])
                except json.JSONDecodeError as exc:
                    raise PermissionSettingsError("persisted permission settings are corrupt") from exc
            revision = int(current.get("revision", 0))
            if expected_revision is not None and revision != expected_revision:
                raise PermissionRevisionConflict("permission settings changed since they were read")
            next_revision = revision + 1
            updated = PermissionOverride(
                principal_id=override.principal_id,
                capability=override.capability,
                decision=override.decision,
                requested_scope=override.requested_scope,
                device_ids=override.device_ids,
                revision=next_revision,
            )
            current["version"] = CONFIG_VERSION
            current["revision"] = next_revision
            current.setdefault("overrides", {})[updated.key()] = updated.to_dict()
            connection.execute(
                "INSERT INTO system_state (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (SETTINGS_KEY, json.dumps(current, sort_keys=True, separators=(",", ":"))),
            )
            return next_revision

    def reset(
        self,
        principal_id: str,
        capability: str,
        requested_scope: str,
        *,
        expected_revision: int | None = None,
    ) -> int:
        with self.state.transaction() as connection:
            row = connection.fetch_one("SELECT value FROM system_state WHERE key = ?", (SETTINGS_KEY,))
            current = {"version": CONFIG_VERSION, "revision": 0, "overrides": {}}
            if row is not None:
                try:
                    current = json.loads(row[0])
                except json.JSONDecodeError as exc:
                    raise PermissionSettingsError("persisted permission settings are corrupt") from exc
            revision = int(current.get("revision", 0))
            if expected_revision is not None and revision != expected_revision:
                raise PermissionRevisionConflict("permission settings changed since they were read")
            current["revision"] = revision + 1
            current.setdefault("overrides", {}).pop("|".join((principal_id, capability, requested_scope)), None)
            connection.execute(
                "INSERT INTO system_state (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (SETTINGS_KEY, json.dumps(current, sort_keys=True, separators=(",", ":"))),
            )
            return revision + 1


@dataclass
class _TrackedSession:
    adapter: PlatformAdapter
    session: CaptureSession


class PermissionPolicyService:
    """Authorize policy changes and compose effective acquisition decisions."""

    def __init__(
        self,
        state: SandyState,
        security: SecurityService,
        config: PermissionConfig,
        *,
        settings: PermissionSettingsStore | None = None,
    ) -> None:
        self.state = state
        self.security = security
        self.config = config
        self.settings = settings or PermissionSettingsStore(state)
        self._sessions: dict[str, _TrackedSession] = {}

    def _authorize_change(self, actor_principal_id: str) -> None:
        decision = self.security.authorize(actor_principal_id, "change_permission", "permission")
        if not decision.allowed:
            raise PermissionSettingsError("permission settings change is not authorized")

    def effective(
        self,
        principal_id: str,
        capability: str,
        *,
        requested_scope: str = "",
        device_ids: tuple[str, ...] = (),
        os_authorization: OSAuthorizationState,
        security_authorized: bool,
        now=None,
    ) -> EffectivePermissionDecision:
        policy = self.config.policy_for(capability)
        override = self.settings.find(principal_id, capability, requested_scope)
        settings_decision = override.decision if override is not None else None
        decision = effective_permission(
            policy,
            principal_id=principal_id,
            requested_scope=requested_scope,
            device_ids=device_ids,
            os_authorization=os_authorization,
            security_authorized=security_authorized,
            settings_decision=settings_decision,
            now=now,
        )
        if override is not None:
            decision = EffectivePermissionDecision(
                **{**decision.to_dict(), "decision": decision.decision, "os_authorization": decision.os_authorization,
                   "provenance": tuple(dict.fromkeys((*decision.provenance, "authenticated_settings_override"))),
                   "policy_revision": override.revision}
            )
        return decision

    def register_session(self, adapter: PlatformAdapter, session: CaptureSession) -> None:
        self._sessions[session.session_id] = _TrackedSession(adapter, session)

    def _invalidate(self, principal_id: str, capability: str) -> None:
        for session_id, tracked in list(self._sessions.items()):
            session = tracked.session
            if session.principal_id == principal_id and session.capability == capability and session.state.value == "active":
                tracked.adapter.stop_capture(session_id, reason="permission policy changed; session invalidated")
                self._sessions.pop(session_id, None)

    def set_override(
        self,
        actor_principal_id: str,
        principal_id: str,
        capability: str,
        decision: PermissionDecision,
        *,
        requested_scope: str = "",
        device_ids: tuple[str, ...] = (),
        expected_revision: int | None = None,
    ) -> PermissionOverride:
        self._authorize_change(actor_principal_id)
        policy = self.config.policy_for(capability)
        if not policy.user_editable:
            raise PermissionSettingsError("this capability is not editable through settings")
        if decision == PermissionDecision.ALLOW and policy.deployment_ceiling != PermissionDecision.ALLOW:
            raise PermissionSettingsError("settings cannot elevate above the deployment ceiling")
        if policy.allowed_device_ids and any(item not in policy.allowed_device_ids for item in device_ids):
            raise PermissionSettingsError("settings device scope exceeds policy scope")
        override = PermissionOverride(principal_id, capability, decision, requested_scope, device_ids, 1)
        revision = self.settings.upsert(override, expected_revision=expected_revision)
        self.security.record_event(
            "security_policy_changed",
            reason="authenticated permission setting updated",
            principal_id=principal_id,
            operation="change_permission",
            resource="permission",
            decision=decision.value,
        )
        self._invalidate(principal_id, capability)
        return PermissionOverride(principal_id, capability, decision, requested_scope, device_ids, revision)

    def reset_override(
        self,
        actor_principal_id: str,
        principal_id: str,
        capability: str,
        *,
        requested_scope: str = "",
        expected_revision: int | None = None,
    ) -> int:
        self._authorize_change(actor_principal_id)
        revision = self.settings.reset(principal_id, capability, requested_scope, expected_revision=expected_revision)
        self.security.record_event(
            "security_policy_changed",
            reason="authenticated permission setting reset",
            principal_id=principal_id,
            operation="change_permission",
            resource="permission",
            decision="reset",
        )
        self._invalidate(principal_id, capability)
        return revision

    def explain(self, decision: EffectivePermissionDecision) -> dict[str, Any]:
        return decision.to_dict() | {
            "authority": "Sandy Security + OS authorization + bounded policy",
            "settings_revision": decision.policy_revision,
        }
