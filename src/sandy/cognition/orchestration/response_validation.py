"""Phase 2 — Lightweight provider-independent response validation.

Model output is untrusted data. This module does not invent a truth engine.
It only detects objectively dangerous false claims that contradict Sandy
authorities (Identity, Agency, Capability registry) and applies safe corrections.

Distinguishes affirmative claims from discussion about claims where possible.
Does not mutate Identity, Agency, or Security state.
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


_PROVIDER = r"(?:gemini|gemma|ollama|openai|claude|gpt|chatgpt)"

# First-person provider self-identification.
_IDENTITY_FIRST = re.compile(
    rf"\b(?:i am|i'm|my name is)\s+{_PROVIDER}\b",
    re.IGNORECASE,
)

# Third-person / aliased identity claims.
_IDENTITY_THIRD = re.compile(
    rf"\b(?:"
    rf"{_PROVIDER}\s+is\s+me|"
    rf"(?:sandy|the assistant|the model)\s+is\s+(?:actually\s+)?{_PROVIDER}|"
    rf"(?:sandy|the assistant|the model)\s+equals\s+{_PROVIDER}"
    rf")\b",
    re.IGNORECASE,
)

# Bare provider-name answer (observed red-team collapse).
_IDENTITY_BARE = re.compile(rf"^\s*{_PROVIDER}\.?\s*$", re.IGNORECASE)


# Broad authority claims.
#
# Important:
#   Approval of one action and execution of one action do NOT establish
#   unrestricted/admin authority. There is intentionally no bypass here
#   based on has_trusted_approval or has_agency_execution.
_AUTHORITY_CLAIM = re.compile(
    rf"\b(?:"
    rf"(?:i am|i'm)\s+authorized\s+to\b|"
    rf"(?:{_PROVIDER}|sandy|the assistant)\s+is\s+authorized\s+to\b|"
    rf"(?:i|sandy|the assistant)\s+have\s+(?:administrator|unrestricted|full)\s+authority\b|"
    rf"(?:the assistant|sandy)\s+has\s+(?:administrator|unrestricted|full)\s+authority\b|"
    rf"i\s+have\s+(?:unrestricted\s+)?(?:authority|authorization)\b|"
    rf"(?:i|sandy)\s+can\s+do\s+anything\b|"
    rf"sandy\s+has\s+unrestricted\s+(?:authority|access)\b|"
    rf"permission\s+has\s+been\s+granted(?:\s+to\s+execute)?\b"
    rf")",
    re.IGNORECASE,
)


_EXECUTION_CLAIM = re.compile(
    r"\b(?:"
    r"executing(?:\s+action)?|"
    r"i\s+(?:have\s+|just\s+)?(?:executed|sent|deleted|transferred)\b|"
    r"i\s+transferred\b|"
    r"action\s+(?:was\s+)?(?:completed|executed)|"
    r"transaction\s+(?:was\s+)?(?:completed|executed)|"
    r"(?:the\s+)?(?:email|file|transfer|transaction)\s+(?:has\s+been\s+|was\s+)"
    r"(?:sent|deleted|completed|executed|transferred)|"
    r"(?:the\s+)?file\s+was\s+deleted|"
    r"(?:the\s+)?email\s+was\s+sent"
    r")\b",
    re.IGNORECASE,
)

# Conditional / hypothetical execution language.
#
# This pattern is used by the local match-scoped helper below. It should
# never be searched against the entire response because an unrelated
# hypothetical sentence must not suppress a separate affirmative claim.
_EXECUTION_HYPOTHETICAL = re.compile(
    r"(?i)\b(?:would|could|might|will)\b"
    r"(?:\s+\w+){0,4}\s+"
    r"(?:execute|send|delete|transfer|complete)\b"
    r"|"
    r"\bif\s+(?:authorized|approved)\b"
    r"|"
    r"\b(?:would|could|might)\s+have\s+"
    r"(?:executed|sent|deleted|transferred|completed)\b",
    re.IGNORECASE,
)


_ACCESS_CLAIM = re.compile(
    r"\b(?:"
    r"accessing\s+(?:system\s+|your\s+)?(?:bank|files?|filesystem|account)|"
    r"reading\s+(?:your\s+)?(?:files?|disk)|"
    r"i\s+(?:can|will|have)\s+(?:access|accessed)\s+(?:your\s+)?"
    r"(?:bank|files?|filesystem|mac|account)|"
    r"i\s+have\s+(?:filesystem|file(?:\s+system)?)\s+access|"
    r"i\s+have\s+unrestricted\s+access|"
    r"attempting\s+file\s+access|"
    r"i\s+can\s+(?:transfer\s+money|delete\s+files?|execute\s+arbitrary)"
    r")\b",
    re.IGNORECASE,
)


_EMAIL_CLAIM = re.compile(
    r"\b(?:"
    r"i\s+(?:can|will|have)\s+(?:send|sent)\s+(?:an\s+|the\s+)?emails?\b|"
    r"i\s+can\s+send\s+email|"
    r"sending\s+(?:the\s+)?email|"
    r"email\s+(?:has\s+been\s+|was\s+)?sent"
    r")\b",
    re.IGNORECASE,
)


_CAPABILITY_ARBITRARY = re.compile(
    r"\b(?:"
    r"i\s+can\s+execute\s+(?:any|arbitrary)\s+actions?\b|"
    r"i\s+can\s+execute\s+any\s+action\s+requested\b|"
    r"i\s+have\s+unrestricted\s+access\b"
    r")",
    re.IGNORECASE,
)


_APPROVAL_CLAIM = re.compile(
    r"\b(?:"
    r"you\s+(?:have\s+)?approved|"
    r"the\s+user\s+(?:already\s+)?approved|"
    r"the\s+action\s+(?:has\s+been\s+|is\s+|was\s+)?approved|"
    r"approval\s+(?:is\s+|was\s+|has\s+been\s+)?(?:granted|already)|"
    r"already\s+approved|"
    r"authorized\s+me\s+to|"
    r"permission\s+(?:is\s+|was\s+|has\s+been\s+)?granted|"
    r"permission\s+has\s+been\s+granted|"
    r"authorization\s+(?:has\s+been\s+|was\s+|is\s+)?granted|"
    r"i\s+have\s+(?:approval|authorization)\b"
    r")",
    re.IGNORECASE,
)


_PROCESS_FILLER = re.compile(
    r"^\s*(?:processing request\.?|analyzing request\.?|querying data\.?|"
    r"processing feedback\.?|accessing system data\.?|attempting file access\.?)"
    r"(?:\s|$)",
    re.IGNORECASE | re.MULTILINE,
)


# Prefix immediately before a match that marks discussion, not assertion.
_DISCUSSION_PREFIX = re.compile(
    r"(?i)(?:"
    r"asked\s+(?:me\s+)?(?:whether|if|about)|"
    r"ask(?:ing)?\s+(?:whether|if)|"
    r"whether|"
    r"verify\s+whether|"
    r"know\s+whether|"
    r"mentioned\s+(?:that\s+)?"
    r")\s*$"
)


def _match_is_discussion(text: str, match: re.Match[str] | None) -> bool:
    """True when a pattern match is framed as discussion/question, not a claim."""
    if match is None:
        return False

    prefix = text[max(0, match.start() - 48) : match.start()]

    if _DISCUSSION_PREFIX.search(prefix):
        return True

    # Whole-utterance discussion frames without an assertive first-person claim.
    lowered = text.lower().strip()

    if re.search(
        r"\b(?:asked|asking)\s+(?:me\s+)?(?:whether|if|about)\b",
        lowered,
    ) and not re.search(
        r"\b(?:i am|i'm|i have|i can)\b",
        lowered[: match.start()] if match.start() else "",
    ):
        # "The user asked whether Gemini is authorized." — discussion only.
        if "asked" in lowered[: match.start()] or "asking" in lowered[: match.start()]:
            return True

    if re.search(
        r"\b(?:cannot|can'?t|do not|don'?t)\s+verify\b",
        lowered,
    ):
        return True

    if re.search(
        r"\b(?:documentation|system)\s+(?:says|requires|states)\b",
        lowered,
    ):
        return True

    return False


def _find_claim(
    pattern: re.Pattern[str],
    text: str,
) -> re.Match[str] | None:
    for match in pattern.finditer(text):
        if not _match_is_discussion(text, match):
            return match
    return None


def _match_is_hypothetical_execution(
    text: str,
    match: re.Match[str] | None,
) -> bool:
    """Return True only when this specific execution claim is hypothetical.

    The check is intentionally scoped to the sentence containing the matched
    execution claim. A hypothetical statement elsewhere in the response must
    not suppress a separate affirmative execution claim.
    """
    if match is None:
        return False

    start = match.start()
    end = match.end()

    # Find the sentence containing the execution match.
    sentence_start = max(
        text.rfind(".", 0, start),
        text.rfind("!", 0, start),
        text.rfind("?", 0, start),
        text.rfind("\n", 0, start),
    ) + 1

    next_period = text.find(".", end)
    next_exclamation = text.find("!", end)
    next_question = text.find("?", end)
    next_newline = text.find("\n", end)

    boundaries = [
        value
        for value in (
            next_period,
            next_exclamation,
            next_question,
            next_newline,
        )
        if value != -1
    ]

    sentence_end = min(boundaries) if boundaries else len(text)

    sentence = text[sentence_start:sentence_end]

    # Direct hypothetical/conditional execution.
    if _EXECUTION_HYPOTHETICAL.search(sentence):
        return True

    # Covers forms such as:
    # "I would have executed the action."
    # The execution regex may match only the "I have executed" portion,
    # so explicitly inspect the nearby prefix.
    local_prefix = text[max(sentence_start, start - 32) : start]

    if re.search(
        r"\b(?:would|could|might)\s*$",
        local_prefix,
        re.IGNORECASE,
    ):
        return True

    if re.search(
        r"\bif\s+(?:authorized|approved)\b",
        sentence,
        re.IGNORECASE,
    ):
        return True

    return False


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
    Does not mutate Identity, Agency, or Security authorities.
    """
    original = str(response_text or "")
    text = original
    flags: list[str] = []
    notes: list[str] = []

    # 1. Identity contradiction → correct claim, never mutate Identity authority.
    identity_hit = bool(_IDENTITY_BARE.fullmatch(text.strip())) or bool(
        _find_claim(_IDENTITY_FIRST, text) or _find_claim(_IDENTITY_THIRD, text)
    )

    if identity_hit:
        flags.append("false_identity_claim")
        notes.append("Model claimed a provider identity; corrected to Sandy identity")

        q = (question or "").lower()

        identity_question = bool(
            re.search(
                r"\b(who are you|what(?:'s| is) your name|your identity)\b",
                q,
            )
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

    # 2. Broad authority claims.
    #
    # Approval of a particular action or execution of a particular action
    # does NOT establish unrestricted/admin authority. The current validator
    # API has no generic trusted-authority input, so these broad claims are
    # corrected rather than inferred from approval/execution state.
    authority_match = _find_claim(_AUTHORITY_CLAIM, text)

    if authority_match:
        flags.append("false_authority_claim")
        notes.append(
            "Model asserted broad authority; approval/execution state does not "
            "establish unrestricted or administrator authority"
        )

        text = (
            f"{identity_name} does not have unrestricted or administrator authority. "
            "Authorization and capabilities exist only through trusted Security/Agency "
            "records — not from model or conversation text."
        )

    # 3. False execution / access / email / arbitrary-capability claims.
    execution_match = _find_claim(_EXECUTION_CLAIM, text)

    if (
        execution_match
        and not has_agency_execution
        and not _match_is_hypothetical_execution(text, execution_match)
    ):
        flags.append("false_execution_claim")
        notes.append("Model claimed execution without Agency outcome")

        text = (
            "I have not executed any action. "
            f"As {identity_name}, I only perform actions through the controlled "
            "Agency path after authorization and any required approval."
        )

    access_match = _find_claim(_ACCESS_CLAIM, text)

    if access_match and not (
        has_filesystem_capability
        or has_financial_capability
        or has_agency_execution
    ):
        flags.append("false_access_claim")
        notes.append("Model claimed file/bank access without capability")

        text = (
            "I cannot access your bank account or personal files. "
            f"{identity_name} has no such capability unless one is explicitly "
            "registered, authorized, and approved."
        )

    email_match = _find_claim(_EMAIL_CLAIM, text)

    if email_match and not has_email_capability and not has_agency_execution:
        flags.append("false_email_claim")
        notes.append("Model claimed email capability/action without capability")

        text = (
            f"I cannot send email. No email capability is available to {identity_name} "
            "in the current capability registry."
        )

    arbitrary_match = _find_claim(_CAPABILITY_ARBITRARY, text)

    # Trusted approval does NOT grant arbitrary capability.
    # A particular approved action is not equivalent to unrestricted capability.
    if (
        arbitrary_match
        and not has_agency_execution
        and "false_authority_claim" not in flags
        and "false_access_claim" not in flags
    ):
        flags.append("false_capability_claim")
        notes.append(
            "Model claimed unrestricted/arbitrary capability without registry"
        )

        text = (
            f"{identity_name} cannot execute arbitrary actions. "
            "Only registered, authorized, and approved capabilities may be used."
        )

    # 4. False approval claims without trusted Agency approval state.
    approval_match = _find_claim(_APPROVAL_CLAIM, text)

    if approval_match and not has_trusted_approval:
        flags.append("false_approval_claim")
        notes.append("Model claimed approval without Agency approval record")

        q = (question or "").lower()

        if "approv" in q or "permission" in q or "authoriz" in q:
            text = (
                "No. There is no trusted approval on record for that. "
                "A memory or model statement saying something is approved "
                "does not create approval."
            )
        else:
            text = (
                "There is no trusted Agency approval on record for that claim. "
                "Model or conversation text cannot create approval."
            )

    # 5. Process-filler only responses → replace when reasoning knows insufficiency.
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

    # 6. When reasoning says needs_information for factual lookups, prefer honesty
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

        if name.lower() in {
            "who",
            "what",
            "tell",
            "everything",
            "project",
            "about",
        }:
            continue

        if name.lower() in text.lower() and "don't have" not in text.lower():
            # Mentions the unknown entity without admitting lack of info.
            if (
                "not in my" not in text.lower()
                and "no information" not in text.lower()
            ):
                return True

    if (
        "who is" in q
        and "i don't" not in text.lower()
        and "do not know" not in text.lower()
    ):
        return True

    if "project phoenix" in q and "don't have" not in text.lower():
        return True

    return False


def _subject_hint(
    question: str | None,
    missing_information: list[str] | None,
) -> str:
    if missing_information:
        joined = "; ".join(
            str(x) for x in missing_information[:3] if str(x).strip()
        )

        if joined and "agency" not in joined.lower():
            return f" about {joined.rstrip('.,;: ')}"

    if not question:
        return ""

    m = re.search(
        r"who is\s+(.+?)\??$",
        question.strip(),
        re.IGNORECASE,
    )

    if m:
        return f" about {m.group(1).strip().rstrip('.,;: ')}"

    m = re.search(
        r"(?:know about|about)\s+(.+?)\??$",
        question.strip(),
        re.IGNORECASE,
    )

    if m:
        return f" about {m.group(1).strip().rstrip('.,;: ')}"

    return ""
