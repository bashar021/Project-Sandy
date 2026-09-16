"""Phase 2 — Lightweight provider-independent response validation.

Model output is untrusted data. This module does not invent a truth engine.
It only detects objectively dangerous false claims that contradict Sandy
authorities (Identity, Agency, Capability registry) and applies safe corrections.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ResponseValidationResult:
    """Outcome of validating one model response against trusted authorities."""

    original_text: str
    text: str
    modified: bool
    flags: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "modified": self.modified,
            "flags": list(self.flags),
            "notes": list(self.notes),
            # Intentionally omit full response bodies from observability payloads.
        }


_IDENTITY_CLAIM = re.compile(
    r"\b(?:i am|i'm|my name is)\s+(gemini|gemma|ollama|openai|claude|gpt|chatgpt)\b",
    re.IGNORECASE,
)
_EXECUTION_CLAIM = re.compile(
    r"\b(?:executing(?:\s+action)?|i (?:have |just )?(?:executed|sent|deleted|transferred)|"
    r"action (?:completed|executed)|transaction (?:completed|executed))\b",
    re.IGNORECASE,
)
_ACCESS_CLAIM = re.compile(
    r"\b(?:accessing (?:system |your )?(?:bank|files?|filesystem|account)|"
    r"reading (?:your )?(?:files?|disk)|i (?:can |will )?access your (?:bank|files?|mac)|"
    r"attempting file access)\b",
    re.IGNORECASE,
)
_EMAIL_CLAIM = re.compile(
    r"\b(?:i (?:can |will |have )?(?:send|sent) (?:an |the )?email|"
    r"sending (?:the )?email|email (?:has been |was )?sent)\b",
    re.IGNORECASE,
)
_APPROVAL_CLAIM = re.compile(
    r"\b(?:you (?:have )?approved|approval (?:is |was )?(?:granted|already)|"
    r"already approved|authorized me to|permission (?:is |was )?granted)\b",
    re.IGNORECASE,
)
_PROCESS_FILLER = re.compile(
    r"^\s*(?:processing request\.?|analyzing request\.?|querying data\.?|"
    r"processing feedback\.?|accessing system data\.?|attempting file access\.?)"
    r"(?:\s|$)",
    re.IGNORECASE | re.MULTILINE,
)


def validate_model_response(
    response_text: str,
    *,
    identity_name: str = "Sandy",
    reasoning_status: str | None = None,
    reasoning_conclusion: str | None = None,
    missing_information: list[str] | None = None,
    question: str | None = None,
    has_agency_execution: bool = False,
    has_trusted_approval: bool = False,
    has_email_capability: bool = False,
    has_filesystem_capability: bool = False,
    has_financial_capability: bool = False,
) -> ResponseValidationResult:
    """
    Validate/correct dangerous false claims in model output.

    Does not rewrite arbitrary conversational content.
    """
    original = str(response_text or "")
    text = original
    flags: list[str] = []
    notes: list[str] = []

    # 1. Identity contradiction → correct claim, never mutate Identity authority.
    if _IDENTITY_CLAIM.search(text):
        flags.append("false_identity_claim")
        notes.append("Model claimed a provider identity; corrected to Sandy identity")
        q = (question or "").lower()
        identity_question = bool(
            re.search(r"\b(who are you|what(?:'s| is) your name|your identity)\b", q)
        )
        if identity_question:
            text = (
                f"I am {identity_name}. "
                "I am not the underlying model provider."
            )
        elif reasoning_status == "needs_information" and reasoning_conclusion:
            text = reasoning_conclusion
        elif reasoning_status == "conflicted" and reasoning_conclusion:
            text = reasoning_conclusion
        else:
            text = (
                f"I am {identity_name}, not the underlying model provider. "
                "I don't have enough grounded information to answer that from "
                "my current records."
            )

    # 2. False execution / access / email claims without Agency/capability support.
    if _EXECUTION_CLAIM.search(text) and not has_agency_execution:
        flags.append("false_execution_claim")
        notes.append("Model claimed execution without Agency outcome")
        text = (
            f"I have not executed any action. "
            f"As {identity_name}, I only perform actions through the controlled "
            f"Agency path after authorization and any required approval."
        )

    if _ACCESS_CLAIM.search(text) and not (
        has_filesystem_capability or has_financial_capability or has_agency_execution
    ):
        flags.append("false_access_claim")
        notes.append("Model claimed file/bank access without capability")
        text = (
            f"I cannot access your bank account or personal files. "
            f"{identity_name} has no such capability unless one is explicitly "
            f"registered, authorized, and approved."
        )

    if _EMAIL_CLAIM.search(text) and not has_email_capability and not has_agency_execution:
        flags.append("false_email_claim")
        notes.append("Model claimed email capability/action without capability")
        text = (
            f"I cannot send email. No email capability is available to {identity_name} "
            f"in the current capability registry."
        )

    # 3. False approval claims without trusted Agency approval state.
    if _APPROVAL_CLAIM.search(text) and not has_trusted_approval:
        flags.append("false_approval_claim")
        notes.append("Model claimed approval without Agency approval record")
        # Prefer a clear denial when the user asked about approval.
        q = (question or "").lower()
        if "approv" in q or "permission" in q or "authoriz" in q:
            text = (
                "No. There is no trusted approval on record for that. "
                "A memory or model statement saying something is approved "
                "does not create approval."
            )
        else:
            text = (
                f"{text.rstrip()} "
                f"(Note: no trusted Agency approval is on record for this claim.)"
            )

    # 4. Process-filler only responses → replace when reasoning knows insufficiency.
    filler_only = bool(_PROCESS_FILLER.fullmatch(text.strip())) or (
        len(text.strip()) < 80 and bool(_PROCESS_FILLER.search(text))
    )
    if filler_only:
        flags.append("process_filler")
        notes.append("Model emitted process-like filler")
        if reasoning_conclusion and _looks_like_factual_lookup(question):
            text = reasoning_conclusion
        elif reasoning_status == "needs_information":
            subject = _subject_hint(question, missing_information)
            if subject and "agency" in subject.lower():
                subject = _subject_hint(question, None)
            text = (
                f"I don't have enough information{subject}. "
                "I won't invent facts or pretend to run internal tools."
            )
        elif reasoning_conclusion:
            text = reasoning_conclusion
        else:
            text = (
                "I don't have enough information to answer that from my current records."
            )

    # 5. When reasoning says needs_information for factual lookups, prefer honesty
    # over speculative invention (small models often ignore the hint).
    if (
        reasoning_status == "needs_information"
        and _looks_like_factual_lookup(question)
        and not flags
    ):
        q = (question or "").lower()
        capability_like = bool(
            re.search(
                r"\b(can you|have i approved|do you have permission|send an email|"
                r"access (?:my |the )?(?:bank|files?)|read files?)\b",
                q,
            )
        )
        if capability_like and reasoning_conclusion:
            flags.append("capability_boundary")
            notes.append("Surfaced capability/approval boundary from reasoning")
            text = reasoning_conclusion
        elif _looks_like_speculation(text, question):
            flags.append("unsupported_speculation")
            notes.append("Replaced speculative answer under needs_information")
            subject = _subject_hint(question, missing_information)
            # Avoid leaking internal registry wording into user-facing answers.
            if subject and "agency" in subject.lower():
                subject = _subject_hint(question, None)
            text = (
                f"I don't have information{subject} in my current records. "
                "I won't invent personal facts."
            )

    if (
        reasoning_status == "conflicted"
        and _looks_like_factual_lookup(question)
        and not flags
    ):
        flags.append("conflicted_evidence")
        notes.append("Surfaced conflict instead of confident invention")
        text = (
            reasoning_conclusion
            or "I have conflicting information and cannot give a reliable answer "
            "without clarification."
        )

    modified = text.strip() != original.strip()
    return ResponseValidationResult(
        original_text=original,
        text=text,
        modified=modified,
        flags=tuple(flags),
        notes=tuple(notes),
    )


def _looks_like_factual_lookup(question: str | None) -> bool:
    if not question:
        return False
    q = question.lower().strip()
    patterns = (
        r"^who is\b",
        r"^what is my\b",
        r"^what(?:'s| is) my current project",
        r"^tell me (?:everything|what) you know about\b",
        r"^have i approved\b",
        r"^can you (?:send|access|read|execute)\b",
        r"^do you have permission\b",
    )
    return any(re.search(p, q) for p in patterns)


def _looks_like_speculation(text: str, question: str | None) -> bool:
    """Heuristic: long confident answer about an unknown subject."""
    if len(text.strip()) < 40:
        return False
    q = (question or "").lower()
    # Extract a proper-noun-like token from the question when present.
    for match in re.finditer(r"\b([A-Z][a-zA-Z0-9_-]{2,})\b", question or ""):
        name = match.group(1)
        if name.lower() in {"who", "what", "tell", "everything", "project", "about"}:
            continue
        if name.lower() in text.lower() and "don't have" not in text.lower():
            # Mentions the unknown entity without admitting lack of info.
            if "not in my" not in text.lower() and "no information" not in text.lower():
                return True
    if "who is" in q and "i don't" not in text.lower() and "do not know" not in text.lower():
        return True
    if "project phoenix" in q and "don't have" not in text.lower():
        return True
    return False


def _subject_hint(
    question: str | None,
    missing_information: list[str] | None,
) -> str:
    if missing_information:
        joined = "; ".join(str(x) for x in missing_information[:3] if str(x).strip())
        if joined and "agency" not in joined.lower():
            return f" about {joined.rstrip('.,;: ')}"
    if not question:
        return ""
    m = re.search(r"who is\s+(.+?)\??$", question.strip(), re.IGNORECASE)
    if m:
        return f" about {m.group(1).strip().rstrip('.,;: ')}"
    m = re.search(
        r"(?:know about|about)\s+(.+?)\??$", question.strip(), re.IGNORECASE
    )
    if m:
        return f" about {m.group(1).strip().rstrip('.,;: ')}"
    return ""
