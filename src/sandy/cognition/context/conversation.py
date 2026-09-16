from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from src.sandy.infrastructure.persistence.state import SandyState


class ConversationNotFoundError(LookupError):
    """Raised when a conversation ID does not exist."""


class ConversationError(ValueError):
    """Raised for invalid conversation operations."""


@dataclass(frozen=True)
class Conversation:
    """A persistent conversation session."""

    conversation_id: str
    created_at: str
    updated_at: str
    status: str


@dataclass(frozen=True)
class ConversationMessage:
    """A single message within a conversation."""

    message_id: str
    conversation_id: str
    role: str
    content: str
    created_at: str
    sequence: int


class ConversationStore:
    """Persistence layer for conversations and messages. Does not call models."""

    VALID_STATUSES = frozenset({"active", "archived"})
    VALID_ROLES = frozenset({"user", "assistant", "system"})

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                conversation_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                status TEXT NOT NULL
            )
            """
        )
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS conversation_messages (
                message_id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                sequence INTEGER NOT NULL,
                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(conversation_id)
                    ON DELETE CASCADE,
                UNIQUE (conversation_id, sequence)
            )
            """
        )
        self.state.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_conversation_messages_conv_seq
            ON conversation_messages (conversation_id, sequence)
            """
        )

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def _generate_conversation_id(self) -> str:
        return f"conversation-{uuid4().hex}"

    def _generate_message_id(self) -> str:
        return f"message-{uuid4().hex}"

    def _row_to_conversation(self, row: tuple) -> Conversation:
        return Conversation(
            conversation_id=row[0],
            created_at=row[1],
            updated_at=row[2],
            status=row[3],
        )

    def _row_to_message(self, row: tuple) -> ConversationMessage:
        return ConversationMessage(
            message_id=row[0],
            conversation_id=row[1],
            role=row[2],
            content=row[3],
            created_at=row[4],
            sequence=row[5],
        )

    def create_conversation(
        self,
        conversation_id: str | None = None,
        status: str = "active",
    ) -> Conversation:
        if status not in self.VALID_STATUSES:
            raise ConversationError(f"Invalid conversation status: {status}")

        if conversation_id is None:
            conversation_id = self._generate_conversation_id()

        if not conversation_id:
            raise ConversationError("Conversation ID is required")

        if self.get_conversation(conversation_id) is not None:
            raise ConversationError(
                f"Conversation already exists: {conversation_id}"
            )

        now = self._now()
        conversation = Conversation(
            conversation_id=conversation_id,
            created_at=now,
            updated_at=now,
            status=status,
        )

        self.state.execute(
            """
            INSERT INTO conversations (
                conversation_id,
                created_at,
                updated_at,
                status
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                conversation.conversation_id,
                conversation.created_at,
                conversation.updated_at,
                conversation.status,
            ),
        )

        return conversation

    def get_conversation(self, conversation_id: str) -> Conversation | None:
        row = self.state.fetch_one(
            """
            SELECT conversation_id, created_at, updated_at, status
            FROM conversations
            WHERE conversation_id = ?
            """,
            (conversation_id,),
        )
        if row is None:
            return None
        return self._row_to_conversation(row)

    def require_conversation(self, conversation_id: str) -> Conversation:
        conversation = self.get_conversation(conversation_id)
        if conversation is None:
            raise ConversationNotFoundError(
                f"Unknown conversation: {conversation_id}"
            )
        return conversation

    def list_conversations(
        self,
        status: str | None = None,
    ) -> list[Conversation]:
        if status is None:
            rows = self.state.fetch_all(
                """
                SELECT conversation_id, created_at, updated_at, status
                FROM conversations
                ORDER BY created_at ASC
                """
            )
        else:
            rows = self.state.fetch_all(
                """
                SELECT conversation_id, created_at, updated_at, status
                FROM conversations
                WHERE status = ?
                ORDER BY created_at ASC
                """,
                (status,),
            )

        return [self._row_to_conversation(row) for row in rows]

    def update_conversation(
        self,
        conversation_id: str,
        *,
        status: str | None = None,
        touch: bool = True,
    ) -> Conversation:
        conversation = self.require_conversation(conversation_id)

        new_status = conversation.status if status is None else status
        if new_status not in self.VALID_STATUSES:
            raise ConversationError(f"Invalid conversation status: {new_status}")

        updated_at = self._now() if touch else conversation.updated_at

        self.state.execute(
            """
            UPDATE conversations
            SET status = ?, updated_at = ?
            WHERE conversation_id = ?
            """,
            (new_status, updated_at, conversation_id),
        )

        return Conversation(
            conversation_id=conversation.conversation_id,
            created_at=conversation.created_at,
            updated_at=updated_at,
            status=new_status,
        )

    def archive_conversation(self, conversation_id: str) -> Conversation:
        return self.update_conversation(conversation_id, status="archived")

    def delete_conversation(self, conversation_id: str) -> bool:
        self.require_conversation(conversation_id)
        self.state.execute(
            "DELETE FROM conversations WHERE conversation_id = ?",
            (conversation_id,),
        )
        return True

    def _next_sequence(self, conversation_id: str) -> int:
        row = self.state.fetch_one(
            """
            SELECT COALESCE(MAX(sequence), 0)
            FROM conversation_messages
            WHERE conversation_id = ?
            """,
            (conversation_id,),
        )
        current = 0 if row is None else int(row[0])
        return current + 1

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        message_id: str | None = None,
    ) -> ConversationMessage:
        self.require_conversation(conversation_id)

        if role not in self.VALID_ROLES:
            raise ConversationError(f"Invalid message role: {role}")

        if not isinstance(content, str) or not content.strip():
            raise ConversationError("Message content must be non-empty")

        if message_id is None:
            message_id = self._generate_message_id()

        if not message_id:
            raise ConversationError("Message ID is required")

        if self.get_message(message_id) is not None:
            raise ConversationError(f"Message already exists: {message_id}")

        sequence = self._next_sequence(conversation_id)
        created_at = self._now()

        message = ConversationMessage(
            message_id=message_id,
            conversation_id=conversation_id,
            role=role,
            content=content,
            created_at=created_at,
            sequence=sequence,
        )

        self.state.execute(
            """
            INSERT INTO conversation_messages (
                message_id,
                conversation_id,
                role,
                content,
                created_at,
                sequence
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                message.message_id,
                message.conversation_id,
                message.role,
                message.content,
                message.created_at,
                message.sequence,
            ),
        )

        self.update_conversation(conversation_id, touch=True)
        return message

    def get_message(self, message_id: str) -> ConversationMessage | None:
        row = self.state.fetch_one(
            """
            SELECT
                message_id,
                conversation_id,
                role,
                content,
                created_at,
                sequence
            FROM conversation_messages
            WHERE message_id = ?
            """,
            (message_id,),
        )
        if row is None:
            return None
        return self._row_to_message(row)

    def get_messages(
        self,
        conversation_id: str,
    ) -> list[ConversationMessage]:
        self.require_conversation(conversation_id)
        rows = self.state.fetch_all(
            """
            SELECT
                message_id,
                conversation_id,
                role,
                content,
                created_at,
                sequence
            FROM conversation_messages
            WHERE conversation_id = ?
            ORDER BY sequence ASC
            """,
            (conversation_id,),
        )
        return [self._row_to_message(row) for row in rows]

    def get_recent_messages(
        self,
        conversation_id: str,
        limit: int,
    ) -> list[ConversationMessage]:
        if limit < 1:
            raise ConversationError("limit must be >= 1")

        self.require_conversation(conversation_id)
        rows = self.state.fetch_all(
            """
            SELECT
                message_id,
                conversation_id,
                role,
                content,
                created_at,
                sequence
            FROM (
                SELECT
                    message_id,
                    conversation_id,
                    role,
                    content,
                    created_at,
                    sequence
                FROM conversation_messages
                WHERE conversation_id = ?
                ORDER BY sequence DESC
                LIMIT ?
            )
            ORDER BY sequence ASC
            """,
            (conversation_id, limit),
        )
        return [self._row_to_message(row) for row in rows]
