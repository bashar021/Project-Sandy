"""Phase 6A Stages 0–2: bounded macOS microphone lifecycle, no live capture."""

from datetime import datetime, timedelta, timezone

import pytest

from src.sandy.cognition.context.devices import CaptureSession, CaptureSessionState
from src.sandy.providers.platforms.macos import MacOSPlatformAdapter
from src.sandy.providers.platforms.macos_helper import MacOSHelperError


class _Operation:
    def __init__(self): self.cancelled = False
    def cancel(self): self.cancelled = True; return True


class _Helper:
    def __init__(self): self.calls = []
    def start_operation(self, **kwargs): self.calls.append(kwargs); return _Operation()


def _active_session(capability="audio.capture", device_ids=("microphone-selected",)):
    now = datetime.now(timezone.utc)
    return CaptureSession("session", "user-primary", capability, "push-to-talk", device_ids,
        "permission:audio", now.isoformat(), (now + timedelta(seconds=5)).isoformat(), CaptureSessionState.ACTIVE)


def test_phase6a_requires_exact_microphone_and_five_second_bound(tmp_path):
    helper = _Helper()
    adapter = MacOSPlatformAdapter(artifact_dir=tmp_path, helper=helper)
    adapter.sessions["session"] = _active_session()
    adapter.capture_microphone("session", duration_seconds=5)
    assert helper.calls[0]["device_ids"] == ("microphone-selected",)
    with pytest.raises(MacOSHelperError, match="1 and 5"):
        adapter.capture_microphone("session", duration_seconds=6)
    adapter.sessions["bad"] = _active_session(device_ids=("a", "b"))
    with pytest.raises(MacOSHelperError, match="one explicitly bound"):
        adapter.capture_microphone("bad", duration_seconds=1)


def test_phase6a_expiry_cancels_active_operation_without_claiming_success(tmp_path):
    helper = _Helper()
    adapter = MacOSPlatformAdapter(artifact_dir=tmp_path, helper=helper)
    session = _active_session()
    adapter.sessions["session"] = session
    operation = adapter.capture_microphone("session", duration_seconds=1)
    result = adapter.poll_session("session", now=datetime.fromisoformat(session.expires_at) + timedelta(seconds=1))
    assert operation.cancelled is True
    assert result.session is not None and result.session.state == CaptureSessionState.EXPIRED
