"""Provider-neutral screen capture with a real macOS implementation.

The service owns request validation and artifact containment. Providers own
platform APIs and permission reporting. No provider may execute arbitrary
commands or write outside the service-controlled artifact directory.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import uuid4


class ScreenCaptureError(RuntimeError):
    pass


@dataclass(frozen=True)
class ScreenCaptureRequest:
    target: str = "all"
    display: int | None = None
    window_id: int | None = None

    def __post_init__(self) -> None:
        if self.target not in {"all", "display", "window"}:
            raise ScreenCaptureError("target must be all, display, or window")
        if self.target == "display" and (self.display is None or self.display < 1):
            raise ScreenCaptureError("display capture requires a positive display number")
        if self.target == "window" and (self.window_id is not None and self.window_id < 0):
            raise ScreenCaptureError("window_id must not be negative")


@dataclass(frozen=True)
class ScreenArtifact:
    artifact_id: str
    path: Path
    provider_id: str
    target: str
    captured_at: str


class ScreenProvider(Protocol):
    provider_id: str

    def permission_status(self) -> str:
        """Return available, denied, unavailable, or unknown."""

    def capture(self, request: ScreenCaptureRequest, output_path: Path) -> None:
        ...


class ScreenCaptureService:
    def __init__(self, provider: ScreenProvider, artifact_dir: Path) -> None:
        self.provider = provider
        self.artifact_dir = artifact_dir.resolve()
        self.artifact_dir.mkdir(parents=True, exist_ok=True)

    def capture(self, request: ScreenCaptureRequest, *, captured_at: str) -> ScreenArtifact:
        status = self.provider.permission_status()
        if status != "available":
            raise ScreenCaptureError(f"screen capture unavailable: permission status is {status}")
        artifact_path = (self.artifact_dir / f"screen-{uuid4().hex}.png").resolve()
        try:
            artifact_path.relative_to(self.artifact_dir)
        except ValueError as exc:  # defensive invariant
            raise ScreenCaptureError("artifact path escaped the capture directory") from exc
        self.provider.capture(request, artifact_path)
        if not artifact_path.is_file():
            raise ScreenCaptureError("screen provider did not produce an artifact")
        return ScreenArtifact(uuid4().hex, artifact_path, self.provider.provider_id, request.target, captured_at)


class MacOSScreenProvider:
    """Real macOS provider using the OS screencapture utility."""

    provider_id = "macos-screen"

    def permission_status(self) -> str:
        if sys.platform != "darwin" or shutil.which("screencapture") is None:
            return "unavailable"
        return "available"

    def capture(self, request: ScreenCaptureRequest, output_path: Path) -> None:
        if self.permission_status() != "available":
            raise ScreenCaptureError("macOS screen capture is unavailable or permission was denied")
        command = ["screencapture", "-x"]
        if request.target == "display":
            command.extend(["-D", str(request.display)])
        elif request.target == "window":
            if request.window_id is None:
                raise ScreenCaptureError("window capture requires an approved window_id")
            command.extend(["-l", str(request.window_id)])
        command.append(str(output_path))
        try:
            completed = subprocess.run(command, check=False, capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ScreenCaptureError("macOS screen capture failed") from exc
        if completed.returncode != 0:
            raise ScreenCaptureError("macOS screen capture failed; permission may be denied")
