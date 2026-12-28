from __future__ import annotations

from src.sandy.cognition.context.devices import PermissionDecision
from src.sandy.core.configuration.config import SandyConfig
from src.sandy.core.kernel.kernel import create_kernel
from src.sandy.providers.models import MockModel


def test_voice_session_has_reconciliation_grace_but_capture_remains_five_seconds(tmp_path):
    config = SandyConfig(
        data_dir=tmp_path,
        local_voice_enabled=True,
        microphone_capture_enabled=True,
        native_sensor_capture_enabled=False,
    )
    kernel = create_kernel(config=config, model=MockModel())
    policy = kernel.permission_policy.config.policy_for("audio.capture")
    assert policy.default_decision is PermissionDecision.ALLOW
    assert policy.duration_seconds == 10
    # The hard recording duration remains part of the macOS adapter, not the
    # session policy envelope.
    from src.sandy.providers.platforms.macos import MacOSPlatformAdapter
    assert MacOSPlatformAdapter.max_local_voice_capture_seconds == 5
    kernel.shutdown()
