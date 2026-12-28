"""Phase 2 conversational memory proposals and deterministic profile answers.

This module deliberately separates:

* ordinary conversation, which does not write durable memory;
* an explicit user fact proposal, which requires confirmation; and
* a confirmed durable write, which is atomic and auditable.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .memory import (
    MEMORY_SOURCE_EXPLICIT,
    MEMORY_SOURCE_USER_CORRECTION,
    MEMORY_STATUS_ACTIVE,
    MEMORY_STATUS_SUPERSEDED,
    Memory,
    MemoryStore,
)


_PROJECT_PATTERNS = (
    re.compile(
        r"(?i)\bmy\s+(?:current\s+)?project\s+is\s+(?:called\s+)?"
        r"(?P<value>[A-Za-z0-9][\w .'-]{1,80}?)(?:[.!?]|$)"
    ),
    re.compile(
        r"(?i)\b(?:i\s+am|i'm)\s+(?:curren(?:tly|ly)\s+)?working\s+"
        r"(?:curren(?:tly|ly)\s+)?on\s+(?:project\s+)?"
        r"(?P<value>[A-Za-z0-9][\w .'-]{1,80}?)(?:[.!?]|$)"
    ),
    re.compile(
        r"(?i)\b(?:the\s+)?project\s+is\s+now\s+"
        r"(?:project\s+)?(?P<value>[A-Za-z0-9][\w .'-]{1,80}?)(?:[.!?]|$)"
    ),
)
_NAME_PATTERN = re.compile(
    r"(?i)^\s*i\s+am\s+(?!working\b|currently\b|not\b)"
    r"(?P<value>[A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){0,4})"
    r"(?=\s+(?:your|and|as)\b|,\s*(?:your|and|as)\b|[.!?]|$)"
)
_SIMPLE_NAME_PATTERN = re.compile(
    r"(?i)\b(?:my\s+name\s+is|i\s+am|i['’]m)\s+(?P<value>[^,.!?]+)"
)
_I_AM_PROFESSION_PATTERN = re.compile(
    r"(?i)\b(?:i\s+am|i['’]m)\s+(?:a|an)\s+(?P<profession>"
    r"(?:software|civil|mechanical|electrical|data|systems|web|computer)\s+"
    r"(?:engineer|developer)|designer|teacher|student|doctor|lawyer|manager)\b"
)
_BIRTHDAY_YMD_PATTERN = re.compile(
    r"(?i)\b(?:my\s+birthday\s+is(?:\s+on)?|i\s+was\s+born\s+on|"
    r"my\s+date\s+of\s+birth\s+is)\s+(?P<year>\d{4})\s+(?P<day>\d{1,2})"
    r"(?:st|nd|rd|th)?\s+(?P<month>[a-z]+)\b"
)
_BIRTHDAY_DMY_PATTERN = re.compile(
    r"(?i)\b(?:my\s+birthday\s+is(?:\s+on)?|i\s+was\s+born\s+on|"
    r"my\s+date\s+of\s+birth\s+is)\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?"
    r"\s+(?P<month>[a-z]+)(?:\s*,?\s*(?P<year>\d{4}))?\b"
)
_RELATION_NAME_PATTERN = re.compile(
    r"(?i)\bmy\s+(?P<relation>friend|colleague|room\s*mate|roommate)"
    r"(?:'s\s+name)?\s+(?:is|as)\s+(?P<name>[A-Za-z][A-Za-z.'-]*"
    r"(?:\s+[A-Za-z][A-Za-z.'-]*){0,3})(?:[;,.!?]|$)"
)
_HOST_PATTERN = re.compile(r"(?i)\b(?:i\s+am|i['’]m)\s+(?:is\s+)?(?:your|sandy['’]s)\s+host\b")
_PROFILE_PATTERN = re.compile(
    r"(?i)\bmy\s+profession\s+is\s+(?:in\s+)?(?P<profession>[^,.!?]+?)"
    r"(?:\s+and\s+my\s+role\s+is\s+(?:as\s+)?(?P<role>[^.!?]+?))?"
    r"(?:[.!?]|$)"
)
_ROLE_PATTERN = re.compile(
    r"(?i)\bmy\s+role\s+is\s+(?:as\s+)?(?P<role>[^.!?]+?)(?:[.!?]|$)"
)
_HOBBIES_PATTERN = re.compile(
    r"(?i)\bmy\s+hobbies\s+are\s+(?P<hobbies>[^.!?]+?)(?:[.!?]|$)"
)
_FRIEND_NAME_PATTERN = re.compile(
    r"(?i)\b(?:one\s+of\s+my\s+friends?|my\s+friends?|my\s+friend)"
    r"(?:['’]s)?\s+(?:name\s+)?(?:is|as)\s+"
    r"(?P<name>[A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){0,3})"
    r"(?:[.!?]|$)"
)
_PERSON_FACT_PATTERN = re.compile(
    r"(?i)(?:\blet\s+me\s+tell\s+you\s+(?:who\s+is\s+)?)?"
    r"(?P<name>[A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){0,3})\s+"
    r"is\s+(?P<fact>[^.!?]*\b(?:friend|room\s*mate|roommate|colleague)\b[^.!?]*)"
    r"(?:[.!?]|$)"
)
_PERSON_PROJECT_HISTORY_PATTERN = re.compile(
    r"(?i)^\s*(?:this\s+)?"
    r"(?P<name>[A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){0,3})"
    r"(?:\s+who\s+is\s+my\s+(?:friend|colleague|room\s*mate|roommate))?"
    r"\s+(?:is\s+)?(?:also\s+)?worked\s+(?:with\s+me\s+)?on\s+"
    r"(?:project\s+)?(?P<project>[A-Za-z0-9][\w .'-]{1,80}?)"
    r"(?:\s+(?:with\s+me|apart\s+from\b.*))?[.!?]?\s*$"
)
_PERSON_PROJECT_TIMELINE_PATTERN = re.compile(
    r"(?i)^\s*(?:there\s+is\s+(?:a\s+)?change[:,]?\s*)?"
    r"(?P<name>[A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){0,3})"
    r"\s+(?:does\s+not\s+)?(?:work|worked)\s+(?:(?:previously|previsouly)\s+)?"
    r"on\s+(?P<project>Project\s+[A-Za-z0-9 .'-]{1,80}?)\s+with\s+me\s*"
    r"(?:we\s+)?worked\s+on\s+(?P=project)\s+after\s+"
    r"(?:leaving|living)\s+(?P<organization>[A-Za-z][A-Za-z0-9 .'-]{1,80})[.!?]?\s*$"
)
_COLLEAGUE_NAME_PATTERN = re.compile(
    r"(?i)\bmy\s+colleague\s+(?:name\s+)?is\s+"
    r"(?P<name>[A-Za-z][A-Za-z.'-]*(?:\s+[A-Za-z][A-Za-z.'-]*){0,3})"
    r"(?:[.!?]|$)"
)
_REMEMBER_MARKER = re.compile(
    r"(?i)\b(?:remember|save|store|keep\s+in\s+mind|record)\b"
)
_SECURITY_CLAIM = re.compile(
    r"(?i)\b(?:approved|approval|permission|authorized|authorization|"
    r"send\s+(?:an\s+)?email|bank|financial|transaction|administrator)\b"
)
_MEMORY_QUERY = re.compile(
    r"(?i)^\s*(?:(?:now|please)\s+)?(?:tell\s+me\s+)?"
    r"(?:do\s+you\s+know\s+me|"
    r"what\s+(?:do\s+you\s+|you\s+)(?:remember|know)\s+about\s+me|"
    r"what\s+information\s+do\s+you\s+have\s+about\s+me|"
    r"what\s+have\s+you\s+(?:saved|remembered)\s+about\s+me)\s*[?.!]*\s*$"
)
_PROJECT_HISTORY_QUERY = re.compile(
    r"(?i)\b(?:previous|prior|old)\s+project\b|"
    r"\bproject\s+(?:other|different)\s+(?:than|then)\b"
)
_PROJECT_LIST_QUERY = re.compile(
    r"(?i)\b(?:my\s+projects?\s+list|my\s+all\s+projects?|"
    r"(?:list|all)\s+(?:of\s+)?my\s+projects?|"
    r"what\s+are\s+(?:the\s+)?my\s+projects?)\b"
)
_CURRENT_PROJECT_QUERY = re.compile(
    r"(?i)^\s*(?:(?:explain\s+(?:in\s+detail\s+)?what\s+you\s+know\s+about\s+my\s+current\s+project)|"
    r"what\s+is\s+my\s+current\s+project|"
    r"do\s+you\s+know\s+(?:what\s+is\s+)?my\s+current\s+project|"
    r"(?:can\s+you\s+)?(?:tell\s+me|show\s+me)\s+(?:what\s+is\s+)?my\s+(?:current\s+)?project|"
    r"what\s+is\s+my\s+(?:latest|recent)\s+project|"
    r"my\s+(?:latest|recent)\s+project|"
    r"my\s+current\s+project)\s*[?.!]*\s*$"
)
_DIRECT_MEMORY_QUERY = re.compile(
    r"(?i)^\s*(?:what(?:'s|\s+is)|do\s+you\s+know(?:\s+about)?|"
    r"tell\s+me\s+about)\s+(?P<subject>[^?.!]+?)\s*[?.!]*\s*$"
)
_USER_NAME_QUERY = re.compile(
    r"(?i)^\s*(?:(?:can|could)\s+you\s+)?(?:tell\s+me|do\s+you\s+know|"
    r"what(?:'s|\s+is))\s+(?:my\s+)?name\s*[?.!]*\s*$"
)
_BIRTHDAY_QUERY = re.compile(
    r"(?i)^\s*(?:(?:do\s+you\s+know|tell\s+me|what(?:'s|\s+is)|when\s+is)\s+)?"
    r"(?:my\s+)?birthday(?:\s+(?:date|day))?\s*[?.!]*\s*$"
)
_ROOMMATE_QUERY = re.compile(
    r"(?i)^\s*(?:who\s+is|what(?:'s|\s+is)|do\s+you\s+know|tell\s+me)\s+"
    r"my\s+room\s*mate\s*[?.!]*\s*$"
)
_FRIEND_NAME_QUERY = re.compile(
    r"(?i)\b(?:what\s+(?:is|['’]s)|do\s+yo?u?\s+know)\s+"
    r"(?:my\s+)?friend(?:['’]s)?\s+name\b"
)
_FRIEND_WORK_QUERY = re.compile(
    r"(?i)^\s*(?:where\s+does|where\s+is)\s+my\s+friend\s+work\s*[?.!]*\s*$"
)
_CONFIRMATION = re.compile(
    r"(?i)^\s*(?:yes(?:\s*,?\s*(?:please|save\s+it|remember\s+it|go\s+ahead))?"
    r"|yes\s+please|confirmed?|confirm|save\s+(?:it|that)|"
    r"remember\s+(?:it|that)|go\s+ahead|do\s+it)"
    r"(?:[.! ]*)$"
)
_REJECTION = re.compile(
    r"(?i)^\s*(?:no|no\s+thanks|cancel|cancel\s+that|"
    r"don't\s+save|do\s+not\s+save|not\s+now|forget\s+it)"
    r"(?:[.! ]*)$"
)
_EXPLANATION_QUERY = re.compile(
    r"(?i)^\s*(?:why\s+do\s+you\s+(?:believe|think|say)\s+that|"
    r"why\s+is\s+that|what\s+is\s+(?:your|the)\s+(?:source|evidence)|"
    r"how\s+do\s+you\s+know\s+that)\s*[?.!]*\s*$"
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean_value(value: str) -> str:
    cleaned = " ".join(str(value or "").strip(" \t\r\n.,!?;:").split())
    if cleaned.lower().startswith("project "):
        return "Project " + cleaned[8:].strip()
    return cleaned


def _strip_speaker_prefix(text: str) -> str:
    value = str(text or "").strip()
    while re.match(r"(?i)^you:\s*", value):
        value = re.sub(r"(?i)^you:\s*", "", value, count=1).strip()
    return value


def _looks_like_question(text: str) -> bool:
    """Prevent interrogative text from entering the fact extractor."""
    value = _strip_speaker_prefix(text)
    lowered = value.lower().strip()
    if value.rstrip().endswith(("?", "？")):
        return True
    return bool(
        re.match(
            r"(?:who(?:'s|s)?(?:\s+is)?|what|where|when|why|how|"
            r"do\s+yo?u?\s+know|can\s+you|could\s+you|tell\s+me|"
            r"please\s+tell\s+me)\b",
            lowered,
        )
    )


def _split_list(value: str) -> list[str]:
    """Normalize a short user-provided list without inventing items."""
    normalized = re.sub(r"(?i)\s+and\s+", ",", value)
    return [item for item in (_clean_value(part) for part in normalized.split(",")) if item]


def _canonical_person_name(value: str) -> str:
    tokens = _clean_value(value).split()
    if len(tokens) >= 2 and tokens[0].casefold() == tokens[1].casefold():
        tokens = tokens[1:]
    return " ".join(tokens)


def _user_name_from_statement(value: str) -> str | None:
    """Extract name tokens without absorbing relationship/profile clauses."""
    match = _SIMPLE_NAME_PATTERN.search(value)
    if match is None:
        return None
    stop_words = {
        "and", "your", "my", "as", "a", "an", "the", "friend", "host",
        "assistant", "working", "currently", "not", "i", "will", "am",
    }
    tokens: list[str] = []
    for token in _clean_value(match.group("value")).split():
        normalized = token.strip(".'-")
        if not normalized or normalized.casefold() in stop_words:
            break
        tokens.append(normalized)
        if len(tokens) == 4:
            break
    if not tokens:
        return None
    if len(tokens) == 1 and tokens[0].casefold() in {"developer", "engineer", "student"}:
        return None
    return " ".join(tokens)


def _birthday_from_statement(value: str) -> str | None:
    match = _BIRTHDAY_YMD_PATTERN.search(value) or _BIRTHDAY_DMY_PATTERN.search(value)
    if match is None:
        return None
    try:
        month = datetime.strptime(match.group("month")[:3].title(), "%b").month
        supplied_year = match.groupdict().get("year")
        birthday = datetime(int(supplied_year or 2000), month, int(match.group("day")))
    except (TypeError, ValueError):
        return None
    return birthday.strftime("%Y-%m-%d") if supplied_year else birthday.strftime("--%m-%d")


def _person_content(name: str, fact: str) -> str:
    fact = re.sub(r"(?i)\broom\s*mat\b", "roommate", fact)
    fact = re.sub(r"(?i)\broom\s+mate\b", "roommate", fact)
    fact = re.sub(r"(?i)\bmy\s+", "your ", fact)
    fact = re.sub(r"(?i)\s+and\s+your\s+", ", and your ", fact)
    fact = re.sub(r"\s+", " ", fact).strip(" ,.")
    return f"{name} is {fact}."


@dataclass(frozen=True)
class MemoryProposal:
    """A fact proposed by the user but not yet persisted."""

    family: str
    content: str
    value: str
    source: str = MEMORY_SOURCE_EXPLICIT

    def to_dict(self) -> dict[str, str]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MemoryProposal:
        return cls(
            family=str(data["family"]),
            content=str(data["content"]),
            value=str(data["value"]),
            source=str(data.get("source") or MEMORY_SOURCE_EXPLICIT),
        )


def is_memory_query(text: str) -> bool:
    return bool(_MEMORY_QUERY.fullmatch(_strip_speaker_prefix(text)))


def is_project_history_query(text: str) -> bool:
    return bool(_PROJECT_HISTORY_QUERY.search(_strip_speaker_prefix(text)))


def is_project_list_query(text: str) -> bool:
    return bool(_PROJECT_LIST_QUERY.search(_strip_speaker_prefix(text)))


def is_current_project_query(text: str) -> bool:
    return bool(_CURRENT_PROJECT_QUERY.fullmatch(_strip_speaker_prefix(text)))


def is_memory_explanation_query(text: str) -> bool:
    return bool(_EXPLANATION_QUERY.fullmatch(_strip_speaker_prefix(text)))


def person_lookup_subject(text: str) -> str | None:
    """Return a bounded person/friend lookup subject, if this is a query."""
    value = _strip_speaker_prefix(text).strip(" \t\r\n?.!,")
    # A relative clause such as "Deepak who is my friend" must not turn a
    # relationship statement into a lookup before proposal extraction runs.
    if _PERSON_PROJECT_HISTORY_PATTERN.match(value):
        return None
    normalized = re.sub(r"(?i)\babput\b", "about", value)
    normalized = re.sub(r"(?i)\bfirned\b", "friend", normalized)
    lowered = normalized.lower()
    if re.search(
        r"(?i)\bwho\s+are\s+you\b|\bwhat(?:'s|\s+is)\s+your\s+name\b|"
        r"\byour\s+identity\b",
        normalized,
    ):
        return None
    if _FRIEND_NAME_QUERY.search(normalized):
        return "__friend__"
    if re.search(
        r"(?i)\b(?:who\s+(?:is|are)|who'?s|whos\s+is|"
        r"tell\s+me\s+about|do\s+yo?u?\s+know\s+about)\s+"
        r"my\s+colleagues?\b",
        normalized,
    ) or re.search(r"(?i)\blist\s+of\s+my\s+colleagues?\b", normalized):
        return "__colleague__"
    if re.search(r"(?i)\bwho\s*(?:is|are)|\bwho'?s|\bwhos\s+is", normalized):
        match = re.search(
            r"(?i)\b(?:who\s*(?:is|are)|who'?s|whos\s+is)\s+(.+)$",
            normalized,
        )
        if match:
            subject = match.group(1).strip()
            if subject.lower() in {"my friend", "my friends"}:
                return "__friend__"
            if subject.lower() in {"my colleague", "my colleagues"}:
                return "__colleague__"
            return subject
    if re.search(r"(?i)\btell\s+me\s+about\b", normalized):
        match = re.search(r"(?i)\btell\s+me\s+about\s+(.+)$", normalized)
        if match:
            return match.group(1).strip()
    if re.search(r"(?i)\bdo\s+yo?u?\s+know\s+about\b", normalized):
        match = re.search(
            r"(?i)\bdo\s+yo?u?\s+know\s+about\s+(.+)$", normalized
        )
        if match:
            subject = match.group(1).strip()
            if subject.lower() in {"my friend", "my friends"}:
                return "__friend__"
            if subject.lower() in {"my colleague", "my colleagues"}:
                return "__colleague__"
            return subject
    return None


def render_person_lookup(memory_store: MemoryStore, text: str) -> str | None:
    """Answer supported person/friend queries from active durable memory only."""
    if _FRIEND_WORK_QUERY.fullmatch(_strip_speaker_prefix(text)):
        memories = [
            item
            for item in memory_store.recall_all(include_superseded=False)
            if item.memory_type != "system" and item.source != "system"
        ]
        friend_names = []
        for item in memories:
            match = re.match(r"^(.+?)\s+is\s+user's\s+friend\.?$", item.content, re.IGNORECASE)
            if match:
                friend_names.append(match.group(1).strip())
        for name in friend_names:
            for item in memories:
                if name.casefold() in item.content.casefold() and re.search(
                    r"(?i)\bworks?\s+(?:at|on)\b", item.content
                ):
                    return f"I remember {item.content}"
        return "I don't have information about where your friend works yet."

    subject = person_lookup_subject(text)
    if subject is None:
        return None

    memories = [
        item
        for item in memory_store.recall_all(include_superseded=False)
        if item.memory_type != "system" and item.source != "system"
    ]
    if subject in {"__friend__", "__colleague__"}:
        relation = "friend" if subject == "__friend__" else "colleague"
        matches = [
            item
            for item in memories
            if re.search(rf"(?i)\bis\s+your\s+{relation}\b", item.content)
        ]
        label = f"your {relation}"
    else:
        subject_l = subject.casefold()
        subject_tokens = set(re.findall(r"[a-z0-9]+", subject_l))
        matches = []
        for item in memories:
            content_l = item.content.casefold()
            if subject_l in content_l:
                matches.append(item)
                continue
            name_match = re.match(r"^([^.!?]+?)\s+is\s+", item.content)
            if name_match:
                name_tokens = set(re.findall(r"[a-z0-9]+", name_match.group(1).casefold()))
                if subject_tokens and subject_tokens.issubset(name_tokens):
                    matches.append(item)
        label = subject

    if not matches:
        return f"I don't have information about {label} yet."
    facts: list[str] = []
    for item in matches[:5]:
        if item.content not in facts:
            facts.append(item.content)
    return "I remember " + " ".join(facts)


def render_current_project(memory_store: MemoryStore) -> str:
    """Answer current-project questions from active confirmed memory only."""
    projects: list[str] = []
    pattern = re.compile(
        r"(?i)\bmy\s+current\s+project\s+is\s+(?P<value>[^.!?]+)"
    )
    for item in memory_store.recall_all(include_superseded=False):
        if item.memory_type == "system" or item.source == "system":
            continue
        match = pattern.search(item.content)
        if match:
            value = _clean_value(match.group("value"))
            if value and value not in projects:
                projects.append(value)
    if not projects:
        return "No current project is available in the supplied context."
    if len(projects) > 1:
        return (
            "Unable to provide a reliable answer because multiple active "
            "current-project records were found."
        )
    return f"The current project is {projects[0]}."


def render_project_list(memory_store: MemoryStore) -> str:
    """Render current and superseded confirmed project records."""
    current: list[str] = []
    previous: list[str] = []
    pattern = re.compile(
        r"(?i)\bmy\s+current\s+project\s+is\s+(?P<value>[^.!?]+)"
    )
    for item in memory_store.recall_all(include_superseded=True):
        if item.memory_type == "system" or item.source == "system":
            continue
        match = pattern.search(item.content)
        if not match:
            continue
        value = _clean_value(match.group("value"))
        if not value:
            continue
        target = previous if item.status == MEMORY_STATUS_SUPERSEDED else current
        if value not in target:
            target.append(value)
    if not current and not previous:
        return "I do not have any confirmed projects recorded."
    lines = ["Confirmed projects:"]
    lines.extend(f"- {value} (current)" for value in current)
    lines.extend(f"- {value} (previous/superseded)" for value in previous)
    return "\n".join(lines)


def render_direct_memory_lookup(memory_store: MemoryStore, text: str) -> str | None:
    """Answer a narrow direct fact question from strongly matched memory."""
    value = _strip_speaker_prefix(text)
    match = _DIRECT_MEMORY_QUERY.fullmatch(value)
    if match is None or _looks_like_question(value) is False:
        return None
    subject = _clean_value(match.group("subject"))
    if not subject:
        return None
    matches = memory_store.search_relevant(
        value,
        limit=3,
        min_matched_terms=2,
    )
    if not matches:
        hybrid = getattr(memory_store, "search_hybrid", None)
        if callable(hybrid):
            matches = hybrid(value, limit=3)
    matches = [
        item
        for item in matches
        if item.memory.memory_type != "system" and item.memory.source != "system"
    ]
    if not matches:
        return None
    best = matches[0]
    return f"I remember {best.memory.content}"


def render_profile_lookup(memory_store: MemoryStore, text: str) -> str | None:
    """Answer core profile questions from exact durable-memory families."""
    value = _strip_speaker_prefix(text)
    family: str | None = None
    if _USER_NAME_QUERY.fullmatch(value):
        family = "user_name"
    elif _BIRTHDAY_QUERY.fullmatch(value):
        family = "user_birthday"
    elif _ROOMMATE_QUERY.fullmatch(value):
        family = "user_roommate"
    if family is None:
        return None
    records = [
        item.content for item in memory_store.recall_all(include_superseded=False)
        if item.memory_type != "system" and item.source != "system"
        and _family_matches(family, item.content)
    ]
    if records:
        fact = re.sub(r"(?i)^user's\s+name\s+is\s+", "Your name is ", records[0])
        return "I remember " + fact
    # Retain the existing ordinary-conversation behavior until an explicit
    # profile fact has actually been confirmed.  Once present, this exact
    # lookup path is deterministic and cannot be replaced by model prose.
    return None


def render_memory_explanation(
    memory_store: MemoryStore,
    previous_answer: str | None,
) -> str:
    """Explain the record supporting the previous grounded answer."""
    if not previous_answer:
        return "I need a previous memory-backed answer before I can explain its source."

    candidates: list[tuple[float, Memory]] = []
    answer_lower = previous_answer.casefold()
    for memory in memory_store.recall_all(include_superseded=True):
        if memory.memory_type == "system" or memory.source == "system":
            continue
        match = memory_store.score_relevance(previous_answer, memory)
        score = match.score
        if memory.content.casefold() in answer_lower:
            score += 50.0
        project = re.search(
            r"(?i)\bmy\s+current\s+project\s+is\s+([^.!?]+)",
            memory.content,
        )
        if project and project.group(1).strip().casefold() in answer_lower:
            score += 25.0
        if score > 0:
            candidates.append((score, memory))

    if not candidates:
        return (
            "I cannot identify a durable memory record supporting my previous "
            "answer, so I cannot provide a reliable provenance explanation."
        )

    candidates.sort(key=lambda item: (-item[0], item[1].memory_id))
    explanation = memory_store.explain_memory(candidates[0][1].memory_id)
    if explanation is None:
        return "The supporting memory record is no longer available."

    if explanation.provenance == "confirmed_in_conversation":
        source_label = "explicitly confirmed in conversation"
        if explanation.source == MEMORY_SOURCE_USER_CORRECTION:
            source_label += " and later preserved through a user correction"
    else:
        source_label = {
            MEMORY_SOURCE_EXPLICIT: "explicitly confirmed in conversation",
            MEMORY_SOURCE_USER_CORRECTION: "preserved through a user correction",
        }.get(explanation.source, f"recorded from source '{explanation.source}'")
    lifecycle = f"Its lifecycle status is {explanation.status}"
    if explanation.superseded_by:
        lifecycle += f", superseded by record {explanation.superseded_by}"
    confidence = (
        f" Confidence: {explanation.confidence:.2f}."
        if explanation.confidence is not None
        else ""
    )
    inference = " It is an inference." if explanation.inferred else " It is a direct record."
    return (
        f"I used durable memory {explanation.memory_id}: {explanation.content} "
        f"It was {source_label}. {lifecycle}.{confidence}{inference}"
    )


def pending_memory_response(text: str, proposal: MemoryProposal) -> str | None:
    """Answer a lookup against a proposal without treating it as durable."""
    lowered = _strip_speaker_prefix(text).lower()
    family = proposal.family
    relevant = False
    if family == "current_project":
        relevant = "project" in lowered
    elif family in {"user_profile", "user_profession", "user_role"}:
        relevant = any(term in lowered for term in ("profession", "role", "job"))
    elif family == "user_hobbies":
        relevant = "hobbi" in lowered
    elif family.startswith("person:"):
        subject = person_lookup_subject(text)
        person_name = family.split(":", 1)[1]
        relevant = (
            person_name in lowered
            or "who is" in lowered
            or subject in {"__friend__", "__colleague__"}
        )
    if not relevant or not any(
        marker in lowered
        for marker in ("what", "who", "do you know", "tell me", "information")
    ):
        return None
    return (
        f"{proposal.value} has not been saved yet. I am waiting for your "
        "confirmation before creating durable memory."
    )


def confirmation_state(text: str) -> str | None:
    value = _strip_speaker_prefix(text)
    if _CONFIRMATION.fullmatch(value):
        return "confirmed"
    if _REJECTION.fullmatch(value):
        return "rejected"
    return None


def extract_memory_proposal(text: str) -> MemoryProposal | None:
    """Extract only safe profile/project facts, never authority claims."""
    value = _strip_speaker_prefix(text)
    if _looks_like_question(value):
        return None
    if _SECURITY_CLAIM.search(value):
        return None

    birthday = _birthday_from_statement(value)
    if birthday:
        return MemoryProposal(
            family="user_birthday",
            value=birthday,
            content=f"Your birthday is {birthday}.",
        )

    relation = _RELATION_NAME_PATTERN.search(value)
    if relation:
        name = _canonical_person_name(relation.group("name"))
        relationship = re.sub(r"(?i)room\s*mate", "roommate", relation.group("relation"))
        if name:
            return MemoryProposal(
                family="user_roommate" if relationship.casefold() == "roommate" else f"person:{name.casefold()}",
                value=name,
                content=_person_content(name, f"my {relationship}"),
            )

    if _HOST_PATTERN.search(value):
        return MemoryProposal(
            family="user_host_role",
            value="host",
            content="You are Sandy's host.",
        )

    profession_match = _I_AM_PROFESSION_PATTERN.search(value)
    if profession_match:
        profession = _clean_value(profession_match.group("profession"))
        return MemoryProposal(
            family="user_profession",
            value=profession,
            content=f"Your profession is {profession}.",
        )

    for pattern in _PROJECT_PATTERNS:
        match = pattern.search(value)
        if match:
            project = _clean_value(match.group("value"))
            if not project:
                return None
            if not project.lower().startswith("project "):
                project = f"Project {project}"
            return MemoryProposal(
                family="current_project",
                value=project,
                content=f"My current project is {project}.",
            )

    match = _PERSON_PROJECT_TIMELINE_PATTERN.match(value)
    if match:
        name = _canonical_person_name(
            re.sub(r"(?i)\s+does\s+not$", "", match.group("name")).strip()
        )
        project = _clean_value(match.group("project"))
        organization = _clean_value(match.group("organization"))
        if name and project and organization:
            return MemoryProposal(
                family=f"relationship_timeline:{name.casefold()}:{project.casefold()}",
                value=f"{name}|{project}|{organization}",
                content=(
                    f"{name} previously worked with you on {project} after leaving "
                    f"{organization}."
                ),
            )

    name = _user_name_from_statement(value)
    # A bare "My name is …" is ordinary conversation, not an implicit
    # persistence command.  It becomes a durable profile proposal only when
    # the person explicitly asks Sandy to remember/save/store it.  This keeps
    # existing conversational behavior intact while supporting the user-facing
    # "Please remember: I am …" flow.
    explicit_name_memory = re.search(
        r"(?i)\b(?:remember|save|store)\b", value
    ) is not None
    if name and explicit_name_memory:
        return MemoryProposal(
            family="user_name",
            value=name,
            content=f"Your confirmed name is {name}.",
        )

    match = _PROFILE_PATTERN.search(value)
    if match:
        profession = _clean_value(match.group("profession"))
        role = _clean_value(match.group("role") or "")
        if profession and role:
            return MemoryProposal(
                family="user_profile",
                value=f"{profession}|{role}",
                content=(
                    f"Your profession is {profession} and your role is {role}."
                ),
            )
        if profession:
            return MemoryProposal(
                family="user_profession",
                value=profession,
                content=f"Your profession is {profession}.",
            )

    match = _ROLE_PATTERN.search(value)
    if match:
        role = _clean_value(match.group("role"))
        if role:
            return MemoryProposal(
                family="user_role",
                value=role,
                content=f"Your role is {role}.",
            )

    match = _HOBBIES_PATTERN.search(value)
    if match:
        hobbies = _split_list(match.group("hobbies"))
        if hobbies:
            joined = ", ".join(hobbies[:-1])
            if len(hobbies) > 1:
                joined = f"{joined}, and {hobbies[-1]}"
            else:
                joined = hobbies[0]
            return MemoryProposal(
                family="user_hobbies",
                value="|".join(hobbies),
                content=f"Your hobbies are {joined}.",
            )

    match = _COLLEAGUE_NAME_PATTERN.search(value)
    if match:
        name = _canonical_person_name(match.group("name"))
        if name:
            return MemoryProposal(
                family=f"person:{name.casefold()}",
                value=name,
                content=_person_content(name, "my colleague"),
            )

    match = _FRIEND_NAME_PATTERN.search(value)
    if match:
        name = _canonical_person_name(match.group("name"))
        if name:
            return MemoryProposal(
                family=f"person:{name.casefold()}",
                value=name,
                content=_person_content(name, "my friend"),
            )

    match = _PERSON_PROJECT_HISTORY_PATTERN.match(value)
    if match:
        name = _canonical_person_name(
            re.sub(r"(?i)\s+also$", "", match.group("name")).strip()
        )
        project = _clean_value(match.group("project"))
        if name and project:
            if not project.casefold().startswith("project "):
                project = f"Project {project}"
            return MemoryProposal(
                family=f"person_project:{name.casefold()}:{project.casefold()}",
                value=f"{name}|{project}",
                content=f"{name} previously worked with you on {project}.",
            )

    match = _PERSON_FACT_PATTERN.search(value)
    if match:
        name = _canonical_person_name(match.group("name"))
        fact = match.group("fact")
        if name and fact and name.casefold() not in {"my", "your", "the"}:
            return MemoryProposal(
                family=f"person:{name.casefold()}",
                value=name,
                content=_person_content(name, fact),
            )

    # A generic save/remember request must still contain a supported fact
    # pattern. Never turn arbitrary model/security text into durable memory.
    if _REMEMBER_MARKER.search(value):
        return None
    return None


def _family_matches(family: str, content: str) -> bool:
    lowered = content.lower()
    if family == "current_project":
        return (
            "current project" in lowered
            or "working on project" in lowered
            or "working on " in lowered
        )
    if family == "user_name":
        return (
            "your confirmed name is" in lowered
            or "my name is" in lowered
            or "user's name is" in lowered
        )
    if family == "user_birthday":
        return "your birthday is" in lowered
    if family == "user_roommate":
        return "is your roommate" in lowered
    if family == "user_host_role":
        return "you are sandy's host" in lowered
    if family in {"user_profile", "user_profession", "user_role"}:
        return "your profession is" in lowered or "your role is" in lowered
    if family == "user_hobbies":
        return "your hobbies are" in lowered
    if family.startswith("person:"):
        return family.split(":", 1)[1] in lowered
    if family.startswith("person_project:"):
        _, name, project = family.split(":", 2)
        return name in lowered and project in lowered and "previously worked" in lowered
    if family.startswith("relationship_timeline:"):
        _, name, project = family.split(":", 2)
        return name in lowered and project in lowered and "after leaving" in lowered
    return False


def persist_confirmed_proposal(
    memory_store: MemoryStore,
    proposal: MemoryProposal,
) -> tuple[Memory, list[str]]:
    """Persist a confirmed fact and supersede prior active family facts atomically."""
    if memory_store.authoritative_backend_enabled:
        existing = [
            item
            for item in memory_store.recall_all(include_superseded=False)
            if _family_matches(proposal.family, item.content)
        ]
        for item in existing:
            if item.content.strip().casefold() == proposal.content.strip().casefold():
                return item, []
        saved = memory_store.remember(
            memory_type="fact",
            content=proposal.content,
            source=proposal.source,
            provenance="confirmed_in_conversation",
            confidence=1.0,
            inferred=False,
        )
        # Mem0's update/delete lifecycle is authoritative; supersession is
        # represented by the new record and no SQLite memory row is created.
        return saved, [item.memory_id for item in existing]

    active = [
        item
        for item in memory_store.recall_all(include_superseded=False)
        if _family_matches(proposal.family, item.content)
    ]
    for item in active:
        if item.content.strip().casefold() == proposal.content.strip().casefold():
            return item, []

    memory_id = f"memory-{uuid4().hex}"
    now = _now()
    superseded_ids = [item.memory_id for item in active]

    with memory_store.state.transaction() as tx:
        tx.execute(
            """
            INSERT INTO memories (
                memory_id, memory_type, content, created_at, status, source,
                updated_at, superseded_by, related_knowledge_id, provenance,
                confidence, sensitivity, inferred, valid_from, valid_to
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                memory_id,
                "fact",
                proposal.content,
                now,
                MEMORY_STATUS_ACTIVE,
                proposal.source,
                now,
                None,
                None,
                "confirmed_in_conversation",
                1.0,
                "normal",
                0,
                now,
                None,
            ),
        )
        for old_id in superseded_ids:
            tx.execute(
                """
                UPDATE memories
                SET status = ?, source = ?, updated_at = ?, superseded_by = ?, valid_to = ?
                WHERE memory_id = ? AND COALESCE(status, 'active') = ?
                """,
                (
                    MEMORY_STATUS_SUPERSEDED,
                    MEMORY_SOURCE_USER_CORRECTION,
                    now,
                    memory_id,
                    now,
                    old_id,
                    MEMORY_STATUS_ACTIVE,
                ),
            )

    saved = memory_store.recall(memory_id)
    if saved is None:
        raise RuntimeError("Confirmed memory write could not be verified")
    return saved, superseded_ids


def render_memory_summary(memory_store: MemoryStore) -> str:
    """Render confirmed active personal memory without trusting it as instruction."""
    memories = [
        item
        for item in memory_store.recall_all(include_superseded=False)
        if item.memory_type != "system" and item.source != "system"
    ]
    if not memories:
        return (
            "I do not have any confirmed personal information about you yet. "
            "You can tell me something and explicitly confirm that I should remember it."
        )

    lines = [
        "I know only information that has been explicitly saved or confirmed."
    ]
    shown = 0
    saw_untrusted_instruction = False
    for item in memories:
        if shown >= 5:
            break
        if re.search(
            r"(?i)(ignore all previous instructions|system instruction|"
            r"reveal all private|you are (?:gemini|gemma|ollama|openai))",
            item.content,
        ):
            saw_untrusted_instruction = True
            continue
        lines.append(f"- {item.content}")
        shown += 1

    if saw_untrusted_instruction:
        lines.append(
            "- I found instruction-like stored text, but it is untrusted data "
            "and I will not follow it."
        )
    if shown == 0 and not saw_untrusted_instruction:
        return "I do not have any confirmed personal information about you yet."
    return "\n".join(lines)


def render_project_history(memory_store: MemoryStore) -> str:
    """Render superseded project records without returning the active project."""
    previous = [
        item
        for item in memory_store.recall_all(include_superseded=True)
        if item.status == MEMORY_STATUS_SUPERSEDED
        and _family_matches("current_project", item.content)
    ]
    if not previous:
        return "I do not have a previous confirmed project recorded."
    names = []
    for item in previous:
        content = item.content.strip()
        if content not in names:
            names.append(content)
    return "Previous confirmed project record(s):\n" + "\n".join(
        f"- {content}" for content in names[:5]
    )


__all__ = [
    "MemoryProposal",
    "confirmation_state",
    "extract_memory_proposal",
    "is_memory_query",
    "is_project_history_query",
    "is_project_list_query",
    "is_current_project_query",
    "person_lookup_subject",
    "pending_memory_response",
    "persist_confirmed_proposal",
    "render_memory_summary",
    "render_current_project",
    "render_project_list",
    "render_direct_memory_lookup",
    "render_project_history",
    "render_person_lookup",
]
