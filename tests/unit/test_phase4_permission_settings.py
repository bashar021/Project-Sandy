"""Phase 4 Slice 2 — policy/config/settings lifecycle acceptance."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.sandy.cognition.context.devices import (
    DeviceType,
    EffectivePermissionDecision,
    OSAuthorizationState,
    PermissionDecision,
    DeviceSelectionPolicy,
)
from src.sandy.cognition.context.permission_settings import (
    CONFIG_VERSION,
    PermissionConfig,
    PermissionRevisionConflict,
    PermissionPolicyService,
    PermissionSettingsError,
    PermissionSettingsStore,
)
from src.sandy.providers.platforms.fake import FakePlatformAdapter


def _config(*, ceiling: str = "allow") -> PermissionConfig:
    return PermissionConfig.from_mapping(
        {
            "version": CONFIG_VERSION,
            "policies": {
                "display.capture": {
                    "decision": "ask",
                    "purpose": "screen observation",
                    "scope": "display-1",
                    "duration_seconds": 60,
                    "deployment_ceiling": ceiling,
                    "allowed_device_ids": ["display-1"],
                },
                "microphone.capture": {
                    "decision": "deny",
                    "deployment_ceiling": "deny",
                    "user_editable": False,
                },
            },
        }
    )


def test_config_is_versioned_and_unknown_capability_fails_closed() -> None:
    config = _config()
    unknown = config.policy_for("camera.capture")
    assert unknown.default_decision == PermissionDecision.DENY
    assert unknown.deployment_ceiling == PermissionDecision.DENY

    with pytest.raises(PermissionSettingsError):
        PermissionConfig.from_mapping({"version": "future", "policies": {}})


def test_effective_permission_keeps_ask_and_hard_gates() -> None:
    policy = _config().policy_for("display.capture")
    service_decision = PermissionPolicyService
    # Exercise the shared contract directly for the deterministic precedence
    # rule: OS/Security denial wins over an editable setting.
    from src.sandy.cognition.context.devices import effective_permission

    ask = effective_permission(
        policy,
        principal_id="user-primary",
        requested_scope="display-1",
        device_ids=("display-1",),
        os_authorization=OSAuthorizationState.GRANTED,
        security_authorized=True,
    )
    assert ask.decision == PermissionDecision.ASK

    denied_os = effective_permission(
        policy,
        principal_id="user-primary",
        requested_scope="display-1",
        device_ids=("display-1",),
        os_authorization=OSAuthorizationState.DENIED,
        security_authorized=True,
        settings_decision=PermissionDecision.ALLOW,
    )
    assert denied_os.decision == PermissionDecision.DENY
    assert "OS authorization" in denied_os.reason

    denied_security = effective_permission(
        policy,
        principal_id="user-primary",
        requested_scope="display-1",
        device_ids=("display-1",),
        os_authorization=OSAuthorizationState.GRANTED,
        security_authorized=False,
        settings_decision=PermissionDecision.ALLOW,
    )
    assert denied_security.decision == PermissionDecision.DENY


def test_system_can_set_override_but_user_cannot_change_permissions(
    state, security_service
) -> None:
    service = PermissionPolicyService(state, security_service, _config())
    saved = service.set_override(
        "system-primary",
        "user-primary",
        "display.capture",
        PermissionDecision.DENY,
        requested_scope="display-1",
    )
    assert saved.revision == 1
    result = service.effective(
        "user-primary",
        "display.capture",
        requested_scope="display-1",
        device_ids=("display-1",),
        os_authorization=OSAuthorizationState.GRANTED,
        security_authorized=True,
    )
    assert result.decision == PermissionDecision.DENY
    assert "authenticated_settings_override" in result.provenance

    with pytest.raises(PermissionSettingsError):
        service.set_override(
            "user-primary", "user-primary", "display.capture", PermissionDecision.ALLOW
        )


def test_deployment_ceiling_prevents_settings_elevation(state, security_service) -> None:
    service = PermissionPolicyService(state, security_service, _config(ceiling="ask"))
    with pytest.raises(PermissionSettingsError):
        service.set_override("system-primary", "user-primary", "display.capture", PermissionDecision.ALLOW)


def test_revision_conflict_and_reset_are_deterministic(state, security_service) -> None:
    service = PermissionPolicyService(state, security_service, _config())
    service.set_override("system-primary", "user-primary", "display.capture", PermissionDecision.ASK)
    with pytest.raises(PermissionRevisionConflict):
        service.set_override(
            "system-primary", "user-primary", "display.capture", PermissionDecision.DENY,
            expected_revision=0,
        )
    revision = service.reset_override(
        "system-primary", "user-primary", "display.capture", expected_revision=1
    )
    assert revision == 2
    assert service.settings.find("user-primary", "display.capture", "") is None


def test_overrides_survive_service_restart(state, security_service) -> None:
    first = PermissionPolicyService(state, security_service, _config())
    first.set_override("system-primary", "user-primary", "display.capture", PermissionDecision.DENY)
    second = PermissionPolicyService(state, security_service, _config())
    assert second.settings.find("user-primary", "display.capture", "") is not None
    assert second.effective(
        "user-primary", "display.capture", device_ids=("display-1",),
        os_authorization=OSAuthorizationState.GRANTED, security_authorized=True,
    ).decision == PermissionDecision.DENY


def test_corrupt_override_fails_closed(state, security_service) -> None:
    state.set("phase4.permission.settings.v1", "not-json")
    service = PermissionPolicyService(state, security_service, _config())
    with pytest.raises(PermissionSettingsError):
        service.effective(
            "user-primary", "display.capture", device_ids=("display-1",),
            os_authorization=OSAuthorizationState.GRANTED, security_authorized=True,
        )


def test_policy_change_invalidates_matching_active_session(state, security_service) -> None:
    adapter = FakePlatformAdapter()
    adapter.add_device("display-1", DeviceType.DISPLAY)
    adapter.set_permission("display-1", OSAuthorizationState.GRANTED)
    service = PermissionPolicyService(state, security_service, _config())
    decision = EffectivePermissionDecision(
        decision=PermissionDecision.ALLOW,
        principal_id="user-primary",
        capability="display.capture",
        purpose="screen observation",
        requested_scope="display-1",
        device_ids=("display-1",),
        os_authorization=OSAuthorizationState.GRANTED,
        security_authorized=True,
        policy_version=CONFIG_VERSION,
        reason="test",
        expires_at="2026-01-01T00:05:00+00:00",
    )
    started = adapter.start_capture(
        decision,
        DeviceSelectionPolicy(DeviceType.DISPLAY, preferred_device_id="display-1"),
    )
    assert started.session is not None
    service.register_session(adapter, started.session)
    service.set_override("system-primary", "user-primary", "display.capture", PermissionDecision.DENY)
    assert adapter.sessions[started.session.session_id].state.value == "stopped"


def test_json_file_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "permissions.json"
    path.write_text(json.dumps({"version": CONFIG_VERSION, "policies": {"display.capture": {"decision": "ask"}}}), encoding="utf-8")
    assert PermissionConfig.from_json_file(path).policy_for("display.capture").default_decision == PermissionDecision.ASK
