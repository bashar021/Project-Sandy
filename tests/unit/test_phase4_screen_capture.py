from pathlib import Path

import pytest

from src.sandy.cognition.context.screen import (
    MacOSScreenProvider,
    ScreenCaptureError,
    ScreenCaptureRequest,
    ScreenCaptureService,
)


def test_screen_request_rejects_unsafe_or_ambiguous_targets():
    with pytest.raises(ScreenCaptureError):
        ScreenCaptureRequest(target="shell")
    with pytest.raises(ScreenCaptureError):
        ScreenCaptureRequest(target="display")
    with pytest.raises(ScreenCaptureError):
        ScreenCaptureRequest(target="window", window_id=-1)


def test_screen_service_fails_closed_when_provider_unavailable(tmp_path: Path):
    service = ScreenCaptureService(MacOSScreenProvider(), tmp_path)
    if service.provider.permission_status() == "unavailable":
        with pytest.raises(ScreenCaptureError, match="unavailable"):
            service.capture(ScreenCaptureRequest(), captured_at="2026-10-07T10:00:00+00:00")


def test_screen_artifacts_are_created_only_inside_controlled_directory(tmp_path: Path):
    service = ScreenCaptureService(MacOSScreenProvider(), tmp_path / "artifacts")
    assert service.artifact_dir == (tmp_path / "artifacts").resolve()
    assert not list(tmp_path.glob("*.png"))
