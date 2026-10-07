from pathlib import Path

import pytest

from src.sandy.cognition.context.screen import (
    MacOSScreenProvider,
    ScreenCaptureError,
    ScreenCaptureRequest,
    ScreenCaptureService,
    ScreenProviderStatus,
    validate_png,
)


def test_screen_request_rejects_unsafe_or_ambiguous_targets():
    with pytest.raises(ScreenCaptureError):
        ScreenCaptureRequest(target="shell")
    with pytest.raises(ScreenCaptureError):
        ScreenCaptureRequest(target="display")
    with pytest.raises(ScreenCaptureError):
        ScreenCaptureRequest(target="window", window_id=-1)
    assert ScreenCaptureRequest(target="current_window").target == "window"


def test_screen_service_fails_closed_when_provider_unavailable(tmp_path: Path):
    service = ScreenCaptureService(MacOSScreenProvider(), tmp_path)
    if service.provider.permission_status() == "unavailable":
        with pytest.raises(ScreenCaptureError, match="unavailable"):
            service.capture(ScreenCaptureRequest(), captured_at="2026-10-07T10:00:00+00:00")


def test_screen_artifacts_are_created_only_inside_controlled_directory(tmp_path: Path):
    service = ScreenCaptureService(MacOSScreenProvider(), tmp_path / "artifacts")
    assert service.artifact_dir == (tmp_path / "artifacts").resolve()
    assert not list(tmp_path.glob("*.png"))


def test_png_validation_rejects_empty_and_corrupt_artifacts(tmp_path: Path):
    empty = tmp_path / "empty.png"
    empty.write_bytes(b"")
    with pytest.raises(ScreenCaptureError):
        validate_png(empty)
    corrupt = tmp_path / "corrupt.png"
    corrupt.write_bytes(b"not-an-image")
    with pytest.raises(ScreenCaptureError):
        validate_png(corrupt)


def test_provider_status_is_explicit():
    assert ScreenProviderStatus.PERMISSION_DENIED == "permission_denied"
    assert ScreenProviderStatus.PERMISSION_REVOKED == "permission_revoked"


def test_display_target_requires_positive_number():
    with pytest.raises(ScreenCaptureError, match="positive display"):
        ScreenCaptureRequest(target="display", display=0)
