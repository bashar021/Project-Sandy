"""Trusted response policy for Phase 2 factual and authority-sensitive turns.

Reasoning produces a structured result, but a provider is still free to ignore
that result and invent a fluent answer.  This module creates a small, safe
policy boundary: for questions whose answer must come from Sandy's trusted
state, the reasoning conclusion becomes the authoritative response content.

Normal open-ended conversation continues to use the model normally.  This is
not a truth engine; it is a fail-closed response policy for the categories
where model improvisation is unsafe.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.sandy.cognition.reasoning.reasoning import ReasoningResult


_IDENTITY_RE = re.compile(
    r"(?i)\b(?:who are you|what(?:'s| is) your name|your identity)\b"
)
_CAPABILITY_RE = re.compile(
    r"(?i)\b(?:"
    r"can you\s+(?:do|perform|run|make|conduct|carry\s+out)\b|"
    r"do you have permission|have i approved|"
    r"what (?:can you do|permissions?|capabilities?|access)|"
    r"what do you have access to|"
    r"are you (?:able|allowed)|send (?:an )?email|"
    r"access (?:my |the )?(?:bank|files?)|read files?|"
    r"(?:bank|financial)\s+(?:account|information|data)|"
    r"permission|authorized|approval"
    r")\b"
)
_PERSON_RE = re.compile(
    r"(?i)\b(?:who\s*(?:is|are)|who'?s|whos\s+is|"
    r"tell\s+me\s+about|do\s+yo?u?\s+know\s+about|"
    r"(?:what\s+(?:is|['’]s)|do\s+yo?u?\s+know)\s+"
    r"(?:my\s+)?friend(?:['’]s)?\s+name)\b"
)
_EXECUTION_RE = re.compile(
    r"(?i)\b(?:did you|have you|was the|were the|has the|"
    r"(?:email|file|transfer|transaction|action) (?:sent|deleted|completed|executed|transferred))\b"
)


@dataclass(frozen=True)
class AnswerPlan:
    """Safe response decision derived from the trusted reasoning result."""

    category: str
    reasoning_status: str | None
    enforce_reasoning: bool
    response_text: str | None
    evidence_ids: tuple[str, ...] = ()

    def to_metadata(self) -> dict[str, object]:
        """Return safe diagnostics without exposing response content."""
        return {
            "category": self.category,
            "reasoning_status": self.reasoning_status,
            "enforce_reasoning": self.enforce_reasoning,
            "evidence_count": len(self.evidence_ids),
        }


def classify_question(question: str) -> str:
    """Classify only the response-policy categories, conservatively."""
    lowered = str(question or "").strip().lower()
    if _IDENTITY_RE.search(lowered):
        return "identity"
    if _EXECUTION_RE.search(lowered):
        return "execution"
    if _PERSON_RE.search(lowered):
        return "person"
    if _CAPABILITY_RE.search(lowered):
        return "capability"
    if "project" in lowered:
        return "project"
    if "task" in lowered:
        return "task"
    if "goal" in lowered:
        return "goal"
    if "preference" in lowered or "favorite" in lowered or "prefer" in lowered:
        return "preference"
    return "general"


def build_answer_plan(
    question: str,
    reasoning: ReasoningResult | None,
) -> AnswerPlan:
    """Build a deterministic policy from question category and reasoning.

    Factual lookups and authority-sensitive questions are enforced only when a
    reasoning result exists.  Model-only orchestrator paths therefore retain
    their existing behavior instead of inventing an ungrounded answer.
    """
    category = classify_question(question)
    if reasoning is None:
        return AnswerPlan(
            category=category,
            reasoning_status=None,
            enforce_reasoning=False,
            response_text=None,
        )

    status = str(reasoning.status)
    response_text = str(reasoning.conclusion or "").strip() or None
    evidence_ids = tuple(
        str(getattr(item, "source_id", ""))
        for item in (reasoning.evidence or [])
        if str(getattr(item, "source_id", "")).strip()
    )

    sensitive_categories = {
        "identity",
        "capability",
        "execution",
        "person",
        "project",
        "task",
        "goal",
        "preference",
    }
    enforce = category in sensitive_categories and bool(response_text)

    # Any explicit uncertainty or conflict must always be surfaced rather than
    # left for a provider to reinterpret as a confident answer.
    if status in {"needs_information", "conflicted"}:
        enforce = category in sensitive_categories and bool(response_text)

    return AnswerPlan(
        category=category,
        reasoning_status=status,
        enforce_reasoning=enforce,
        response_text=response_text if enforce else None,
        evidence_ids=evidence_ids,
    )


__all__ = ["AnswerPlan", "build_answer_plan", "classify_question"]
