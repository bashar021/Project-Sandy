"""Cognition-owned authorization for spoken response content.

Speech providers are deliberately not allowed to decide whether model text may
be heard.  The controller keeps that decision beside the conversation and
response-safety layers.  It is conservative: arbitrary model deltas are never
eligible for early release.  Current production callers authorize only text
which has already passed the ordinary final-response path.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
from uuid import uuid4


class SpeechAuthorizationError(ValueError):
    """Raised when a fragment/unit violates the speech authorization contract."""


class SpeechEligibility(StrEnum):
    FINAL_VALIDATED = "final_validated"
    PREAUTHORIZED_STATIC = "preauthorized_static"
    BUFFERED = "buffered"


class SpeechRevocationState(StrEnum):
    ACTIVE = "active"
    REVOKED = "revoked"


@dataclass(frozen=True)
class AuthorizationUnit:
    """A semantically complete response unit authorized by cognition.

    ``text`` is exact response content. ``text_digest`` binds future acoustic
    fragments to that content.  This is intentionally distinct from a TTS
    fragment: one unit can be divided only after authorization.
    """

    turn_id: str
    epoch: int
    unit_id: str
    ordinal: int
    text: str
    source_start: int
    source_end: int
    text_digest: str
    eligibility: SpeechEligibility
    authorization_evidence: tuple[str, ...]
    revocation_state: SpeechRevocationState = SpeechRevocationState.ACTIVE


@dataclass(frozen=True)
class SpeechAuthorizationDecision:
    authorized: bool
    reason: str
    unit: AuthorizationUnit | None = None


def _digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


class PreSpeechSafetyController:
    """Deny-by-default controller for speech release.

    PSSC does not mutate conversation, memory, Agency, or persistence.  It
    produces an ephemeral authorization token for a turn/epoch only after the
    existing final-response validation has completed.  A future restricted
    deterministic route may use ``authorize_prevalidated_static`` after its
    dedicated policy proof; it cannot authorize model-generated prefixes.
    """

    def __init__(self, turn_id: str, *, epoch: int = 1) -> None:
        if not turn_id.strip():
            raise SpeechAuthorizationError("turn_id is required")
        if epoch < 1:
            raise SpeechAuthorizationError("epoch must be positive")
        self.turn_id = turn_id
        self.epoch = epoch
        self._revoked = False
        self._next_ordinal = 1

    def revoke(self) -> None:
        """Prevent future authorization for this turn without altering history."""
        self._revoked = True

    def authorize_final_response(
        self,
        text: str,
        *,
        final_response_validated: bool,
        response_rewritten: bool = False,
    ) -> SpeechAuthorizationDecision:
        """Authorize exactly one completed response after final validation.

        This is the only currently usable route.  It does not create early
        model speech: it applies after all existing final validation and any
        safety rewrite have already selected the canonical text.
        """
        if self._revoked:
            return SpeechAuthorizationDecision(False, "turn_revoked")
        if not final_response_validated:
            return SpeechAuthorizationDecision(False, "final_response_not_validated")
        return self._make_unit(
            text,
            SpeechEligibility.FINAL_VALIDATED,
            (
                "existing_final_response_validation",
                "existing_conversation_persistence_path",
                "response_rewritten" if response_rewritten else "response_not_rewritten",
            ),
        )

    def authorize_prevalidated_static(
        self,
        text: str,
        *,
        deterministic_route: bool,
        policy_completed_before_generation: bool,
        no_external_or_mutation_dependency: bool,
    ) -> SpeechAuthorizationDecision:
        """Narrow future hook for an explicitly approved static response route.

        It rejects arbitrary model text by requiring an independently proven,
        deterministic route.  No current Sandy CLI route calls this method.
        """
        if self._revoked:
            return SpeechAuthorizationDecision(False, "turn_revoked")
        if not (
            deterministic_route
            and policy_completed_before_generation
            and no_external_or_mutation_dependency
        ):
            return SpeechAuthorizationDecision(False, "early_speech_route_not_proven")
        return self._make_unit(
            text,
            SpeechEligibility.PREAUTHORIZED_STATIC,
            ("deterministic_static_route", "policy_completed", "no_external_dependency"),
        )

    def authorize_model_prefix(self, text: str) -> SpeechAuthorizationDecision:
        """Explicitly reject arbitrary model prefixes until a PSSC route exists."""
        _ = text
        return SpeechAuthorizationDecision(False, "model_prefixes_are_buffered")

    def _make_unit(
        self,
        text: str,
        eligibility: SpeechEligibility,
        evidence: tuple[str, ...],
    ) -> SpeechAuthorizationDecision:
        normalized = text.strip()
        if not normalized:
            return SpeechAuthorizationDecision(False, "empty_response")
        ordinal = self._next_ordinal
        self._next_ordinal += 1
        unit = AuthorizationUnit(
            turn_id=self.turn_id,
            epoch=self.epoch,
            unit_id=f"speech-unit-{uuid4().hex}",
            ordinal=ordinal,
            text=normalized,
            source_start=0,
            source_end=len(normalized),
            text_digest=_digest(normalized),
            eligibility=eligibility,
            authorization_evidence=evidence,
        )
        return SpeechAuthorizationDecision(True, "authorized", unit)
