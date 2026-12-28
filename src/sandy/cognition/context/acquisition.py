"""Phase 4 Slice 4 bounded, provider-neutral sensor acquisition gateway."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4

from src.sandy.cognition.context.devices import (
    AdapterResult,
    AdapterResultStatus,
    CaptureSession,
    CaptureSessionState,
    DeviceSelectionPolicy,
    DeviceType,
    EffectivePermissionDecision,
    OSAuthorizationState,
    PermissionDecision,
    PlatformAdapter,
    SensorObservation,
)
from src.sandy.cognition.context.device_manager import DeviceInventoryService
from src.sandy.cognition.context.observations import ContextObservationService, Observation
from src.sandy.cognition.context.permission_settings import PermissionPolicyService
from src.sandy.security.authorization import SecurityService


class AcquisitionError(ValueError):
    """Raised for invalid or unauthorized acquisition requests."""


class AcquisitionMode(StrEnum):
    SCREEN_FRAME = "screen_frame"
    SCREEN_FRAMES = "screen_frames"
    AUDIO_SAMPLE = "audio_sample"
    LOCATION_ONCE = "location_once"
    SENSOR_ONCE = "sensor_once"


@dataclass(frozen=True)
class AcquisitionRequest:
    principal_id: str
    conversation_id: str
    capability: str
    purpose: str
    device_type: DeviceType
    selection: DeviceSelectionPolicy
    mode: AcquisitionMode
    max_duration_seconds: int
    context_scope: str
    freshness_seconds: int = 300
    cancellation_reference: str | None = None
    requested_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        for value, label in ((self.principal_id, "principal_id"), (self.conversation_id, "conversation_id"),
                             (self.capability, "capability"), (self.purpose, "purpose"), (self.context_scope, "context_scope")):
            if not isinstance(value, str) or not value.strip():
                raise AcquisitionError(f"{label} is required")
        if self.max_duration_seconds <= 0 or self.max_duration_seconds > 3600:
            raise AcquisitionError("max_duration_seconds must be between 1 and 3600")
        if self.freshness_seconds <= 0:
            raise AcquisitionError("freshness_seconds must be positive")
        if self.requested_at.tzinfo is None:
            raise AcquisitionError("requested_at must include a timezone")


@dataclass(frozen=True)
class AcquisitionResult:
    status: AdapterResultStatus
    reason: str
    session: CaptureSession | None = None
    observation: Observation | None = None
    adapter_result: AdapterResult | None = None


class SensorAcquisitionService:
    """Single gateway for bounded acquisition and context ingestion."""

    max_observation_payload_bytes = 1_048_576

    def __init__(
        self,
        adapter: PlatformAdapter,
        inventory: DeviceInventoryService,
        policy: PermissionPolicyService,
        security: SecurityService,
        observations: ContextObservationService,
    ) -> None:
        self.adapter = adapter
        self.inventory = inventory
        self.policy = policy
        self.security = security
        self.observations = observations
        self.sessions: dict[str, AcquisitionRequest] = {}
        self._adapter_sessions: dict[str, CaptureSession] = {}
        self._accepted_observations: set[str] = set()

    def start(self, request: AcquisitionRequest, *, now: datetime | None = None) -> AcquisitionResult:
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        permission = self.security.authorize(request.principal_id, "read", "context")
        if not permission.allowed:
            return AcquisitionResult(AdapterResultStatus.DENIED, "Sandy Security denied context acquisition")
        snapshot = self.inventory.snapshot(request.device_type)
        if snapshot.status != AdapterResultStatus.OK:
            return AcquisitionResult(snapshot.status, snapshot.reason, adapter_result=snapshot)
        selected = self.inventory.select(request.selection)
        if selected.status != AdapterResultStatus.OK:
            return AcquisitionResult(selected.status, selected.reason, adapter_result=selected)
        device_ids = tuple(item.device_id for item in selected.devices)
        if request.max_duration_seconds > self.policy.config.policy_for(request.capability).duration_seconds:
            return AcquisitionResult(AdapterResultStatus.INVALID, "requested duration exceeds policy limit")
        os_state = self.adapter.os_authorization(request.capability, device_ids)
        decision = self.policy.effective(
            request.principal_id, request.capability,
            requested_scope=request.context_scope, device_ids=device_ids,
            os_authorization=os_state, security_authorized=True, now=current,
        )
        if decision.decision != PermissionDecision.ALLOW:
            return AcquisitionResult(AdapterResultStatus.DENIED, decision.reason)
        # The adapter is called only after the inventory, policy, OS, and
        # Security gates have all been evaluated at the acquisition boundary.
        adapter_result = self.adapter.start_capture(decision, request.selection, now=current)
        if adapter_result.status != AdapterResultStatus.OK or adapter_result.session is None:
            return AcquisitionResult(adapter_result.status, adapter_result.reason, adapter_result=adapter_result)
        session = replace(
            adapter_result.session,
            conversation_id=request.conversation_id,
            mode=request.mode.value,
            policy_revision=decision.policy_revision,
            inventory_revision=snapshot.inventory_revision,
            cancellation_reference=request.cancellation_reference,
        )
        self.sessions[session.session_id] = request
        self._adapter_sessions[session.session_id] = session
        self.policy.register_session(self.adapter, session)
        self.observations.register_source(
            source_id=session.session_id, source_kind="sensor",
            scope=request.context_scope, trust_profile="untrusted",
            metadata={"capability": request.capability, "simulated": session.simulated},
        )
        return AcquisitionResult(AdapterResultStatus.OK, "bounded acquisition started", session=session, adapter_result=adapter_result)

    def status(self, session_id: str) -> AcquisitionResult:
        request = self.sessions.get(session_id)
        if request is None:
            return AcquisitionResult(AdapterResultStatus.INVALID, "unknown acquisition session")
        result = self.adapter.poll_session(session_id) if hasattr(self.adapter, "poll_session") else AdapterResult(AdapterResultStatus.UNSUPPORTED, "adapter cannot poll sessions")
        if result.session is not None:
            self._adapter_sessions[session_id] = result.session
        return AcquisitionResult(result.status, result.reason, session=result.session, adapter_result=result)

    def stop(self, session_id: str, *, reason: str = "stopped", cancelled: bool = False) -> AcquisitionResult:
        if session_id not in self.sessions:
            return AcquisitionResult(AdapterResultStatus.INVALID, "unknown acquisition session")
        result = self.adapter.stop_capture(session_id, reason=reason)
        if result.status != AdapterResultStatus.OK or result.session is None:
            current = self._adapter_sessions.get(session_id)
            if current is not None:
                unresolved = replace(current, state=CaptureSessionState.TERMINATION_UNCONFIRMED, termination_reason=reason)
                self._adapter_sessions[session_id] = unresolved
                return AcquisitionResult(result.status, "capture termination could not be confirmed", session=unresolved, adapter_result=result)
            return AcquisitionResult(result.status, result.reason, adapter_result=result)
        session = result.session
        if cancelled and session.state == CaptureSessionState.STOPPED:
            session = replace(session, state=CaptureSessionState.CANCELLED)
        self._adapter_sessions[session_id] = session
        return AcquisitionResult(AdapterResultStatus.OK, "capture termination confirmed", session=session, adapter_result=result)

    def ingest(self, session_id: str, sensor_observation: SensorObservation, *, now: datetime | None = None) -> AcquisitionResult:
        request = self.sessions.get(session_id)
        session = self._adapter_sessions.get(session_id)
        if request is None or session is None:
            return AcquisitionResult(AdapterResultStatus.INVALID, "unknown acquisition session")
        # Poll before validating payload timestamps. This prevents a late
        # callback from using an in-memory ACTIVE snapshot after expiry.
        if hasattr(self.adapter, "poll_session"):
            if now is None:
                polled = self.adapter.poll_session(session_id)
            else:
                try:
                    polled = self.adapter.poll_session(session_id, now=now)
                except TypeError:
                    # Older adapters use their own authoritative clock. Keep
                    # compatibility without bypassing the status check.
                    polled = self.adapter.poll_session(session_id)
            if polled.session is not None:
                session = polled.session
                self._adapter_sessions[session_id] = session
        if session.state != CaptureSessionState.ACTIVE:
            return AcquisitionResult(AdapterResultStatus.DENIED, "session is not active; observation rejected")
        if sensor_observation.device_id not in session.device_ids:
            return AcquisitionResult(AdapterResultStatus.INVALID, "observation device is outside session binding")
        if sensor_observation.capability != session.capability:
            return AcquisitionResult(AdapterResultStatus.INVALID, "observation capability does not match session")
        if sensor_observation.provenance.get("session_id") != session_id:
            return AcquisitionResult(AdapterResultStatus.INVALID, "observation provenance is not bound to the session")
        if sensor_observation.observation_id in self._accepted_observations:
            return AcquisitionResult(AdapterResultStatus.INVALID, "duplicate observation rejected")
        try:
            payload_bytes = len(json.dumps(sensor_observation.value, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
        except (TypeError, ValueError, UnicodeError):
            return AcquisitionResult(AdapterResultStatus.INVALID, "observation payload is not valid JSON")
        if payload_bytes > self.max_observation_payload_bytes:
            return AcquisitionResult(AdapterResultStatus.INVALID, "observation payload exceeds the bounded limit")
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        observed = datetime.fromisoformat(sensor_observation.observed_at)
        started = datetime.fromisoformat(session.started_at)
        if observed < started or observed > current:
            return AcquisitionResult(AdapterResultStatus.INVALID, "observation timestamp is outside session interval")
        if not sensor_observation.is_fresh(current):
            return AcquisitionResult(AdapterResultStatus.INVALID, "stale observation rejected")
        expiry = min(
            current + timedelta(seconds=request.freshness_seconds),
            datetime.fromisoformat(session.expires_at),
        ).isoformat()
        context_observation = self.observations.record_observation(
            source_id=session.session_id,
            subject=request.capability,
            predicate=request.mode.value,
            value=sensor_observation.value,
            observed_at=sensor_observation.observed_at,
            received_at=current.isoformat(),
            expires_at=expiry,
            scope=request.context_scope,
            confidence=sensor_observation.quality if sensor_observation.quality is not None else 1.0,
            provenance={
                "adapter": sensor_observation.source_reference,
                "device_id": sensor_observation.device_id,
                "session_id": session_id,
                "simulated": session.simulated,
                "trust": "untrusted",
            },
        )
        self._accepted_observations.add(sensor_observation.observation_id)
        return AcquisitionResult(AdapterResultStatus.OK, "observation accepted into Current Situation", session=session, observation=context_observation)

    def cancel(self, session_id: str) -> AcquisitionResult:
        return self.stop(session_id, reason="user cancellation", cancelled=True)
