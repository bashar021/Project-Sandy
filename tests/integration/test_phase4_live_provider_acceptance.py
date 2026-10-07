"""Opt-in real-provider gates from Phase 4 LIVE_PROVIDER_ACCEPTANCE.MD.

These tests never substitute mock providers. Permission-sensitive tests are
opt-in so normal CI/regression runs remain safe and deterministic.
"""

import os
import sys
from pathlib import Path

import pytest

from src.sandy.cognition.context.screen import (
    MacOSScreenProvider,
    ScreenCaptureError,
    ScreenCaptureRequest,
    ScreenCaptureService,
    ScreenProviderStatus,
)


LIVE = os.environ.get("SANDY_LIVE_ACCEPTANCE") == "1"


@pytest.mark.skipif(not LIVE, reason="set SANDY_LIVE_ACCEPTANCE=1 for real-provider acceptance")
def test_real_macos_screen_provider_status():
    if sys.platform != "darwin":
        pytest.skip("macOS provider acceptance requires macOS")
    provider = MacOSScreenProvider()
    assert provider.permission_status() in {
        ScreenProviderStatus.AVAILABLE,
        ScreenProviderStatus.UNAVAILABLE,
        ScreenProviderStatus.PERMISSION_DENIED,
        ScreenProviderStatus.PERMISSION_REVOKED,
    }


@pytest.mark.skipif(not LIVE, reason="set SANDY_LIVE_ACCEPTANCE=1 for real-provider acceptance")
def test_real_macos_screen_capture_when_permission_is_available(tmp_path: Path):
    if sys.platform != "darwin":
        pytest.skip("macOS provider acceptance requires macOS")
    provider = MacOSScreenProvider()
    if provider.permission_status() != ScreenProviderStatus.AVAILABLE:
        pytest.skip("Screen Recording permission/provider unavailable; run manual denial gate")
    artifact = ScreenCaptureService(provider, tmp_path).capture(
        ScreenCaptureRequest(target="all"), captured_at="live-acceptance"
    )
    assert artifact.path.is_file()
    assert artifact.width and artifact.height
    assert artifact.provenance["provider"] == provider.provider_id


@pytest.mark.skipif(not LIVE, reason="set SANDY_LIVE_ACCEPTANCE=1 for real-provider acceptance")
def test_real_macos_display_capture_when_permission_is_available(tmp_path: Path):
    if sys.platform != "darwin":
        pytest.skip("macOS provider acceptance requires macOS")
    provider = MacOSScreenProvider()
    if provider.permission_status() != ScreenProviderStatus.AVAILABLE:
        pytest.skip("Screen Recording permission/provider unavailable")
    artifact = ScreenCaptureService(provider, tmp_path).capture(
        ScreenCaptureRequest(target="display", display=1), captured_at="live-acceptance"
    )
    assert artifact.target == "display"
    assert artifact.provenance["capture_type"] == "display"
    assert artifact.width and artifact.height


@pytest.mark.skipif(not LIVE, reason="set SANDY_LIVE_ACCEPTANCE=1 for real-provider acceptance")
def test_current_window_requires_explicit_approved_window_id(tmp_path: Path):
    if sys.platform != "darwin":
        pytest.skip("macOS provider acceptance requires macOS")
    provider = MacOSScreenProvider()
    if provider.permission_status() != ScreenProviderStatus.AVAILABLE:
        pytest.skip("Screen Recording permission/provider unavailable")
    with pytest.raises(ScreenCaptureError, match="window_id"):
        ScreenCaptureService(provider, tmp_path).capture(
            ScreenCaptureRequest(target="current_window"), captured_at="live-acceptance"
        )
