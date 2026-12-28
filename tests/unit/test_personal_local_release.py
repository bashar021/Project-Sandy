from __future__ import annotations

from pathlib import Path

import pytest

from src.sandy.cognition.context.screen import (
    ScreenCaptureError,
    ScreenCaptureRequest,
    ScreenCaptureService,
)
from src.sandy.core.configuration.config import ConfigurationError, get_config
from src.sandy.interfaces.cli.phase4 import handle_phase4_request


def test_personal_local_profile_disables_deferred_capabilities(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SANDY_RELEASE_PROFILE", "personal-local-v1")
    monkeypatch.setenv("SANDY_DATA_DIR", str(tmp_path))
    config = get_config()
    assert config.environment == "personal-production"
    assert config.native_sensor_capture_enabled is False
    assert config.external_integrations_enabled is False
    assert config.remote_device_control_enabled is False
    assert config.background_voice_enabled is False


def test_personal_local_voice_profile_enables_only_bounded_microphone(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SANDY_RELEASE_PROFILE", "personal-local-voice-v1")
    monkeypatch.setenv("SANDY_DATA_DIR", str(tmp_path))
    config = get_config()
    assert config.local_voice_enabled is True
    assert config.microphone_capture_enabled is True
    assert config.native_sensor_capture_enabled is False
    assert config.background_voice_enabled is False
    assert config.external_integrations_enabled is False


def test_unknown_release_profile_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SANDY_RELEASE_PROFILE", "enable-everything")
    with pytest.raises(ConfigurationError, match="SANDY_RELEASE_PROFILE"):
        get_config()


def test_personal_local_profile_refuses_screen_cli_and_service(kernel) -> None:
    kernel.config = type(kernel.config)(
        **{**kernel.config.__dict__, "release_profile": "personal-local-v1", "native_sensor_capture_enabled": False}
    )
    response = handle_phase4_request(kernel, "take a screenshot")
    assert response is not None and "intentionally disabled" in response
    service = ScreenCaptureService(kernel.screen.provider, kernel.state.database_path.parent / "disabled-artifacts", enabled=False)
    with pytest.raises(ScreenCaptureError, match="disabled"):
        service.capture(ScreenCaptureRequest(), captured_at="2026-10-10T00:00:00+00:00")
