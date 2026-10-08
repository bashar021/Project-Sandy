"""Narrow, authenticated IPC client for an optional Windows native helper.

The helper is deliberately a local child process, not a network service.  It
is only a transport: Sandy Security and the Slice 4 acquisition service still
decide whether a request is authorized.  The client validates the protocol,
request correlation, bounded duration, and session authorization reference.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from typing import Any
from uuid import uuid4


class WindowsHelperError(RuntimeError):
    """The Windows helper could not provide a trustworthy typed result."""


@dataclass(frozen=True)
class WindowsHelperResponse:
    request_id: str
    status: str
    payload: dict[str, Any]


class WindowsHelperOperation:
    """Retained native process for one bounded Windows acquisition."""

    def __init__(self, process: subprocess.Popen[str], request_id: str, protocol_version: int) -> None:
        self.process = process
        self.request_id = request_id
        self.protocol_version = protocol_version

    def poll(self) -> WindowsHelperResponse | None:
        if self.process.poll() is None:
            return None
        output = self.process.stdout.read() if self.process.stdout else ""
        if self.process.returncode != 0:
            raise WindowsHelperError("Windows helper operation exited with failure")
        if len(output.encode("utf-8")) > WindowsHelperClient.max_response_bytes:
            raise WindowsHelperError("Windows helper operation response exceeded the bounded size")
        try:
            response = json.loads((output or "").splitlines()[-1])
        except (IndexError, json.JSONDecodeError) as exc:
            raise WindowsHelperError("Windows helper operation returned invalid protocol data") from exc
        if not isinstance(response, dict) or response.get("version") != self.protocol_version or response.get("request_id") != self.request_id:
            raise WindowsHelperError("Windows helper operation response did not match request")
        status = response.get("status")
        if not isinstance(status, str) or status not in WindowsHelperClient._statuses:
            raise WindowsHelperError("Windows helper operation returned an invalid status")
        return WindowsHelperResponse(self.request_id, status, response)

    def cancel(self) -> bool:
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        return self.process.poll() is not None


class WindowsHelperClient:
    """Supervised JSON-lines client with no public listener or shell fallback."""

    protocol_version = 1
    max_response_bytes = 1_048_576
    _statuses = {
        "ok", "granted", "denied", "restricted", "undetermined", "unknown",
        "unavailable", "unsupported", "failed", "pending", "timeout",
    }

    def __init__(self, executable: str, *, timeout_seconds: float = 10.0) -> None:
        if not executable or not executable.strip():
            raise ValueError("helper executable is required")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.executable = executable
        self.timeout_seconds = timeout_seconds

    def request(
        self,
        operation: str,
        *,
        capability: str,
        authorization_reference: str | None = None,
        device_ids: tuple[str, ...] = (),
        duration_seconds: int | None = None,
        target: dict[str, Any] | None = None,
    ) -> WindowsHelperResponse:
        allowed_operations = {
            "discover", "permission_status", "request_permission", "start",
            "stop", "cancel", "health",
        }
        if operation not in allowed_operations:
            raise WindowsHelperError("unsupported Windows helper operation")
        if not capability or not capability.strip():
            raise WindowsHelperError("capability is required")
        if operation in {"start", "stop", "cancel"} and not authorization_reference:
            raise WindowsHelperError("session-bound authorization reference is required")
        if duration_seconds is not None and not 1 <= duration_seconds <= 3600:
            raise WindowsHelperError("helper duration is outside the bounded range")
        request_id = f"windows-helper-request-{uuid4().hex}"
        message = {
            "version": self.protocol_version,
            "request_id": request_id,
            "operation": operation,
            "capability": capability,
            "authorization_reference": authorization_reference,
            "device_ids": list(device_ids),
            "duration_seconds": duration_seconds,
            "target": target or {},
        }
        try:
            completed = subprocess.run(
                [self.executable],
                input=json.dumps(message, separators=(",", ":")) + "\n",
                text=True,
                capture_output=True,
                timeout=self.timeout_seconds,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise WindowsHelperError("Windows helper failed or timed out") from exc
        if completed.returncode != 0:
            raise WindowsHelperError("Windows helper exited with failure")
        if len((completed.stdout or "").encode("utf-8")) > self.max_response_bytes:
            raise WindowsHelperError("Windows helper response exceeded the bounded size")
        try:
            response = json.loads((completed.stdout or "").splitlines()[-1])
        except (IndexError, json.JSONDecodeError) as exc:
            raise WindowsHelperError("Windows helper returned invalid protocol data") from exc
        if not isinstance(response, dict):
            raise WindowsHelperError("Windows helper response must be an object")
        if response.get("version") != self.protocol_version or response.get("request_id") != request_id:
            raise WindowsHelperError("Windows helper response did not match request")
        status = response.get("status")
        if not isinstance(status, str) or status not in self._statuses:
            raise WindowsHelperError("Windows helper returned an invalid status")
        return WindowsHelperResponse(request_id, status, response)

    def start_operation(
        self,
        *,
        capability: str,
        authorization_reference: str,
        device_ids: tuple[str, ...],
        duration_seconds: int,
        target: dict[str, Any] | None = None,
    ) -> WindowsHelperOperation:
        if not capability or not capability.strip() or not authorization_reference:
            raise WindowsHelperError("capability and session authorization are required")
        if not 1 <= duration_seconds <= 3600:
            raise WindowsHelperError("helper duration is outside the bounded range")
        request_id = f"windows-helper-request-{uuid4().hex}"
        message = {
            "version": self.protocol_version,
            "request_id": request_id,
            "operation": "start",
            "capability": capability,
            "authorization_reference": authorization_reference,
            "device_ids": list(device_ids),
            "duration_seconds": duration_seconds,
            "target": target or {},
        }
        try:
            process = subprocess.Popen(
                [self.executable], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True,
            )
            if process.stdin is None:
                raise WindowsHelperError("Windows helper stdin is unavailable")
            process.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
            process.stdin.close()
        except (OSError, AttributeError) as exc:
            raise WindowsHelperError("Windows helper operation could not start") from exc
        return WindowsHelperOperation(process, request_id, self.protocol_version)
