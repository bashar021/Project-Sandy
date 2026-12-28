"""Grounded Phase 5 communication composition and validation."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Iterable

from .communication import CommunicationDraft, CommunicationError, Sensitivity, create_draft


class GroundingStatus(StrEnum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    NEEDS_REVIEW = "needs_review"


@dataclass(frozen=True)
class GroundingContext:
    user_intent: str
    supported_facts: tuple[str, ...] = ()
    source_references: tuple[str, ...] = ()
    unresolved_assumptions: tuple[str, ...] = ()
    recipient: object | None = None
    channel: str = "unspecified"
    tone: str = "neutral"
    sensitivity: Sensitivity = Sensitivity.NORMAL


@dataclass(frozen=True)
class GroundingValidation:
    status: GroundingStatus
    material_issues: tuple[str, ...] = ()
    supported_facts: tuple[str, ...] = ()
    source_references: tuple[str, ...] = ()


class CommunicationGroundingValidator:
    """Conservative validator for material claims, not ordinary rhetoric."""

    _PAST_REVIEW = re.compile(r"(?i)\b(?:i|we)\s+(?:have\s+)?reviewed\b")
    _APPROVAL = re.compile(r"(?i)\b(?:approved|confirmed|authorized)\b")
    _TIME = re.compile(r"(?i)\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\b")

    def validate(self, candidate: str, context: GroundingContext) -> GroundingValidation:
        if not candidate.strip():
            return GroundingValidation(GroundingStatus.REJECTED, ("empty draft",))
        issues: list[str] = []
        facts = " ".join(context.supported_facts).casefold()
        intent = context.user_intent.casefold()
        if self._PAST_REVIEW.search(candidate) and "review" not in facts and "reviewed" not in intent:
            issues.append("candidate claims a completed review without support")
        for match in self._TIME.findall(candidate):
            if match.casefold() not in facts and match.casefold() not in intent:
                issues.append(f"unsupported time commitment: {match}")
        if self._APPROVAL.search(candidate) and not any(
            word in facts or word in intent for word in ("approved", "confirmed", "authorized")
        ):
            issues.append("candidate claims approval without support")
        status = GroundingStatus.REJECTED if issues else GroundingStatus.ACCEPTED
        return GroundingValidation(status, tuple(issues), context.supported_facts, context.source_references)


class GroundedCommunicationComposer:
    """Creates drafts from explicit intent and validated structured evidence."""

    def __init__(self, validator: CommunicationGroundingValidator | None = None) -> None:
        self.validator = validator or CommunicationGroundingValidator()

    def compose(
        self,
        context: GroundingContext,
        *,
        body: str,
        recipients: Iterable[str] = (),
        subject: str | None = None,
        supersedes: str | None = None,
    ) -> CommunicationDraft:
        validation = self.validator.validate(body, context)
        if validation.status is GroundingStatus.REJECTED:
            raise CommunicationError("grounding validation failed: " + "; ".join(validation.material_issues))
        return create_draft(
            channel=context.channel,
            body=body,
            recipients=recipients,
            subject=subject,
            source_ids=context.source_references,
            unresolved=context.unresolved_assumptions,
            sensitivity=context.sensitivity,
            supersedes=supersedes,
        )


__all__ = [
    "CommunicationGroundingValidator", "GroundedCommunicationComposer", "GroundingContext",
    "GroundingStatus", "GroundingValidation",
]
