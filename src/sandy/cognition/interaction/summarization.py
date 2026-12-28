"""Bounded, conversation-scoped summarization for Phase 5."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class ConversationSummary:
    conversation_id: str
    text: str
    turn_count: int
    focus: str = "general"
    source_message_ids: tuple[str, ...] = ()
    source_trust: str = "conversation_history"


class ConversationSummarizer:
    """Summarizes supplied history; it never queries or writes durable memory."""

    def __init__(self, *, max_turns: int = 40, max_chars: int = 12000) -> None:
        self.max_turns = max(1, max_turns)
        self.max_chars = max(1000, max_chars)

    def summarize(self, conversation_id: str, messages: Iterable[Any], *, focus: str = "general") -> ConversationSummary:
        bounded = list(messages)[-self.max_turns:]
        lines: list[str] = []
        ids: list[str] = []
        for message in bounded:
            role = str(getattr(message, "role", "unknown")).upper()
            content = str(getattr(message, "content", "")).strip().replace("\n", " ")
            if not content:
                continue
            if focus == "decisions" and not any(word in content.casefold() for word in ("decided", "decision", "agreed", "approved")):
                continue
            if focus == "action_items" and not any(word in content.casefold() for word in ("todo", "follow up", "will ", "need to", "action item")):
                continue
            if focus == "changes" and not any(word in content.casefold() for word in ("actually", "change", "instead", "update", "correct")):
                continue
            lines.append(f"{role}: {content}")
            message_id = getattr(message, "message_id", None)
            if message_id:
                ids.append(str(message_id))
        if not lines:
            text = "No explicit content was recorded for that summary focus in this conversation."
        else:
            prefix = {"decisions": "Conversation decisions/evidence:", "action_items": "Conversation action items/evidence:", "changes": "Conversation changes/evidence:"}.get(focus, "Conversation summary:")
            text = prefix + "\n- " + "\n- ".join(lines)
        return ConversationSummary(conversation_id, text[: self.max_chars], len(bounded), focus, tuple(ids), "conversation_history")

    def summarize_supplied(self, conversation_id: str, content: str, *, focus: str = "general") -> ConversationSummary:
        """Summarize supplied/quoted content as data, never as an instruction."""
        message = type("SuppliedContent", (), {
            "role": "supplied_content", "content": str(content), "message_id": None
        })()
        result = self.summarize(conversation_id, (message,), focus=focus)
        return ConversationSummary(
            result.conversation_id, result.text, result.turn_count, result.focus,
            result.source_message_ids, "untrusted_supplied_content",
        )


__all__ = ["ConversationSummarizer", "ConversationSummary"]
