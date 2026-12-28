#!/usr/bin/env python3
"""Report Phase 4 live-provider acceptance readiness.

This script performs only safe provider discovery/status checks. It does not
mock providers, change OS permissions, record audio, or claim unavailable
external integrations passed. Permission-changing and recovery scenarios stay
manual as documented in LIVE_PROVIDER_ACCEPTANCE.MD.
"""

from __future__ import annotations

import json
import platform
import sys
from datetime import datetime, timezone

from src.sandy.cognition.context.screen import MacOSScreenProvider, ScreenProviderStatus


def check_screen() -> dict[str, str]:
    provider = MacOSScreenProvider()
    status = provider.permission_status() if sys.platform == "darwin" else ScreenProviderStatus.UNAVAILABLE
    return {"status": "ready" if status == ScreenProviderStatus.AVAILABLE else "external_pending", "provider_status": status,
            "manual": "Test denial, revocation, display/window capture, and recovery on the real host."}


def external_pending(name: str, requirement: str) -> dict[str, str]:
    return {"status": "external_pending", "provider": name, "requirement": requirement}


def main() -> int:
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "gates": {
            "screen": check_screen(),
            "location": external_pending("real location provider", "Location Services permission and provider integration"),
            "audio": external_pending("real microphone provider", "microphone permission and capture provider"),
            "vision": external_pending("real vision provider", "configured provider and real image artifact"),
            "physical": external_pending("physical sensor/device", "real hardware; optional for Phase 4"),
            "recovery": {"status": "manual_required", "manual": "Stop/revoke each available provider, verify safe failure, restore it, verify fresh evidence."},
        },
        "rule": "external_pending and manual_required are not passing results",
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
