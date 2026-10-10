"""Narrow supervised IPC client for the approved macOS sensor helper.

The helper is launched as a child process with stdin/stdout pipes; it is not a
network service. Every request carries a protocol version, request id, and
Slice 4 authorization context. The client validates typed responses and never
treats helper output as permission by itself.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from typing import Any
from uuid import uuid4


class MacOSHelperError(RuntimeError):
    pass


@dataclass(frozen=True)
class HelperResponse:
    request_id: str
    status: str
    payload: dict[str, Any]


class HelperOperation:
    """Retained per-acquisition helper process with active cancellation."""

    def __init__(self, process: subprocess.Popen[str], request_id: str, protocol_version: int, cleanup_paths: tuple[str, ...] = ()) -> None:
        self.process = process
        self.request_id = request_id
        self.protocol_version = protocol_version
        self.cleanup_paths = cleanup_paths

    def poll(self) -> HelperResponse | None:
        if self.process.poll() is None:
            return None
        output = self.process.stdout.read() if self.process.stdout else ""
        if self.process.returncode != 0:
            raise MacOSHelperError("macOS helper operation exited with failure")
        try:
            response = json.loads((output or "").splitlines()[-1])
        except (IndexError, json.JSONDecodeError) as exc:
            raise MacOSHelperError("macOS helper operation returned invalid protocol data") from exc
        if not isinstance(response, dict) or response.get("version") != self.protocol_version or response.get("request_id") != self.request_id:
            raise MacOSHelperError("macOS helper operation response did not match request")
        status = response.get("status")
        if not isinstance(status, str):
            raise MacOSHelperError("macOS helper operation returned invalid status")
        return HelperResponse(self.request_id, status, response)

    def cancel(self) -> bool:
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        terminated = self.process.poll() is not None
        if terminated:
            for path in self.cleanup_paths:
                try:
                    import os
                    os.unlink(path)
                except FileNotFoundError:
                    pass
                except OSError:
                    pass
        return terminated


class MacOSHelperClient:
    protocol_version = 1
    max_response_bytes = 1_048_576

    def __init__(self, executable: str, *, timeout_seconds: float = 10.0) -> None:
        if not executable or not executable.strip():
            raise ValueError("helper executable is required")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.executable = executable
        self.timeout_seconds = timeout_seconds

    def request(self, operation: str, *, capability: str, authorization_reference: str | None = None,
                device_ids: tuple[str, ...] = (), duration_seconds: int | None = None,
                target: dict[str, Any] | None = None) -> HelperResponse:
        if operation not in {"discover", "permission_status", "request_permission", "start", "stop", "cancel"}:
            raise MacOSHelperError("unsupported helper operation")
        if not capability or not capability.strip():
            raise MacOSHelperError("capability is required")
        if operation in {"start", "stop", "cancel"} and not authorization_reference:
            raise MacOSHelperError("session-bound authorization reference is required")
        if duration_seconds is not None and not 1 <= duration_seconds <= 3600:
            raise MacOSHelperError("helper duration is outside the bounded range")
        request_id = f"helper-request-{uuid4().hex}"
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
                [self.executable], input=json.dumps(message, separators=(",", ":")) + "\n",
                text=True, capture_output=True, timeout=self.timeout_seconds, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise MacOSHelperError("macOS helper failed or timed out") from exc
        if completed.returncode != 0:
            raise MacOSHelperError("macOS helper exited with failure")
        if len((completed.stdout or "").encode("utf-8")) > self.max_response_bytes:
            raise MacOSHelperError("macOS helper response exceeded the bounded size")
        try:
            response = json.loads((completed.stdout or "").splitlines()[-1])
        except (IndexError, json.JSONDecodeError) as exc:
            raise MacOSHelperError("macOS helper returned invalid protocol data") from exc
        if not isinstance(response, dict):
            raise MacOSHelperError("macOS helper response must be an object")
        if response.get("version") != self.protocol_version or response.get("request_id") != request_id:
            raise MacOSHelperError("macOS helper response did not match request")
        status = response.get("status")
        if not isinstance(status, str) or status not in {"ok", "granted", "denied", "restricted", "undetermined", "unknown", "unavailable", "unsupported", "failed", "pending"}:
            raise MacOSHelperError("macOS helper returned an invalid status")
        return HelperResponse(request_id, status, response)

    def start_operation(
        self,
        *,
        capability: str,
        authorization_reference: str,
        device_ids: tuple[str, ...],
        duration_seconds: int,
        target: dict[str, Any] | None = None,
        cleanup_paths: tuple[str, ...] = (),
    ) -> HelperOperation:
        if not capability or not capability.strip() or not authorization_reference:
            raise MacOSHelperError("capability and session authorization are required")
        if not 1 <= duration_seconds <= 3600:
            raise MacOSHelperError("helper duration is outside the bounded range")
        request_id = f"helper-request-{uuid4().hex}"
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
                raise MacOSHelperError("macOS helper stdin is unavailable")
            process.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
            process.stdin.close()
        except (OSError, AttributeError) as exc:
            raise MacOSHelperError("macOS helper operation could not start") from exc
        return HelperOperation(process, request_id, self.protocol_version, cleanup_paths)
