"""Provider-neutral screen capture with a real macOS implementation.

The service owns request validation and artifact containment. Providers own
platform APIs and permission reporting. No provider may execute arbitrary
commands or write outside the service-controlled artifact directory.
"""

from __future__ import annotations

import shutil
import struct
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import uuid4


class ScreenCaptureError(RuntimeError):
    pass


class ScreenProviderStatus:
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    PERMISSION_DENIED = "permission_denied"
    PERMISSION_REVOKED = "permission_revoked"
    FAILED = "failed"


@dataclass(frozen=True)
class ScreenCaptureRequest:
    target: str = "all"
    display: int | None = None
    window_id: int | None = None
    approved_device_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.target == "current_window":
            object.__setattr__(self, "target", "window")
        if self.target not in {"all", "display", "window"}:
            raise ScreenCaptureError("target must be all, display, or window")
        if self.target == "display" and (self.display is None or self.display < 1):
            raise ScreenCaptureError("display capture requires a positive display number")
        if self.target == "window" and (self.window_id is not None and self.window_id < 0):
            raise ScreenCaptureError("window_id must not be negative")
        if any(not isinstance(item, str) or not item.strip() for item in self.approved_device_ids):
            raise ScreenCaptureError("approved_device_ids must contain non-empty identifiers")
        if len(set(self.approved_device_ids)) != len(self.approved_device_ids):
            raise ScreenCaptureError("approved_device_ids must be unique")


@dataclass(frozen=True)
class ScreenArtifact:
    artifact_id: str
    path: Path
    provider_id: str
    target: str
    captured_at: str
    mime_type: str = "image/png"
    width: int | None = None
    height: int | None = None
    provenance: dict[str, str] | None = None


def validate_png(path: Path) -> tuple[int, int]:
    """Validate a PNG artifact and return dimensions; reject partial output."""
    try:
        with path.open("rb") as stream:
            header = stream.read(24)
    except OSError as exc:
        raise ScreenCaptureError("screenshot artifact cannot be read") from exc
    if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ScreenCaptureError("screenshot artifact is not a valid PNG")
    width, height = struct.unpack(">II", header[16:24])
    if width == 0 or height == 0:
        raise ScreenCaptureError("screenshot artifact has invalid dimensions")
    return width, height


class ScreenProvider(Protocol):
    provider_id: str

    def permission_status(self) -> str:
        """Return available, denied, unavailable, or unknown."""

    def capture(self, request: ScreenCaptureRequest, output_path: Path) -> None:
        ...


class ScreenCaptureService:
    def __init__(self, provider: ScreenProvider, artifact_dir: Path, *, enabled: bool = True) -> None:
        self.provider = provider
        self.artifact_dir = artifact_dir.resolve()
        self.enabled = enabled
        self.artifact_dir.mkdir(parents=True, exist_ok=True)

    def capture(self, request: ScreenCaptureRequest, *, captured_at: str, operation_id: str | None = None) -> ScreenArtifact:
        if not self.enabled:
            raise ScreenCaptureError("screen capture is disabled by the active release profile")
        status = self.provider.permission_status()
        if status != ScreenProviderStatus.AVAILABLE:
            raise ScreenCaptureError(f"screen capture unavailable: permission status is {status}")
        artifact_path = (self.artifact_dir / f"screen-{uuid4().hex}.png").resolve()
        try:
            artifact_path.relative_to(self.artifact_dir)
        except ValueError as exc:  # defensive invariant
            raise ScreenCaptureError("artifact path escaped the capture directory") from exc
        try:
            if operation_id is not None and getattr(self.provider, "supports_operation_id", False):
                self.provider.capture(request, artifact_path, operation_id=operation_id)  # type: ignore[call-arg]
            else:
                self.provider.capture(request, artifact_path)
            if not artifact_path.is_file() or artifact_path.stat().st_size == 0:
                raise ScreenCaptureError("screen provider did not produce a complete artifact")
            width, height = validate_png(artifact_path)
        except Exception:
            try:
                artifact_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise
        return ScreenArtifact(
            uuid4().hex, artifact_path, self.provider.provider_id, request.target,
            captured_at, width=width, height=height,
            provenance={"provider": self.provider.provider_id, "capture_type": request.target},
        )


class MacOSScreenProvider:
    """Real macOS provider using the OS screencapture utility."""

    provider_id = "macos-screen"
    supports_operation_id = True
    _active_processes: dict[str, subprocess.Popen[str]] = {}

    def permission_status(self) -> str:
        if sys.platform != "darwin" or shutil.which("screencapture") is None:
            return ScreenProviderStatus.UNAVAILABLE
        return ScreenProviderStatus.AVAILABLE

    def capture(self, request: ScreenCaptureRequest, output_path: Path, *, operation_id: str | None = None) -> None:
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
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if operation_id:
                self._active_processes[operation_id] = process
            stdout, stderr = process.communicate(timeout=30)
            completed = subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
        except subprocess.TimeoutExpired as exc:
            process.kill()
            process.wait(timeout=5)
            raise ScreenCaptureError("macOS screen capture failed") from exc
        except OSError as exc:
            raise ScreenCaptureError("macOS screen capture failed") from exc
        finally:
            if operation_id:
                self._active_processes.pop(operation_id, None)
        if completed.returncode != 0:
            diagnostic = (completed.stderr or completed.stdout or "").lower()
            if request.target == "display":
                raise ScreenCaptureError(f"display {request.display} is unavailable")
            status = ScreenProviderStatus.PERMISSION_DENIED if "permission" in diagnostic or "denied" in diagnostic else ScreenProviderStatus.FAILED
            raise ScreenCaptureError(f"macOS screen capture failed: {status}")

    def cancel(self, operation_id: str) -> bool:
        process = self._active_processes.get(operation_id)
        if process is None:
            return False
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        return process.poll() is not None
