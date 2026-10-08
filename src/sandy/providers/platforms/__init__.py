"""Platform adapter contracts and deterministic test adapters."""

from .fake import FakePlatformAdapter, FakePlatformClock
from .macos import MacOSPlatformAdapter
from .windows import WindowsPlatformAdapter
from .windows_helper import WindowsHelperClient, WindowsHelperError

__all__ = [
    "FakePlatformAdapter", "FakePlatformClock", "MacOSPlatformAdapter",
    "WindowsPlatformAdapter", "WindowsHelperClient", "WindowsHelperError",
]
