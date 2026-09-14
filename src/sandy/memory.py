from dataclasses import dataclass
from datetime import datetime, timezone
from .state import SandyState
from uuid import uuid4
@dataclass
class Memory:
    """A single piece of Sandy's persistent memory."""

    memory_id: str
    memory_type: str
    content: str
    created_at: str


class MemoryStore:
    """Stores and retrieves Sandy's memories."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS memories (
                memory_id TEXT PRIMARY KEY,
                memory_type TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
    def _generate_memory_id(self) -> str:
        return f"memory-{uuid4().hex}"
    def remember(
        self,
        memory_type: str,
        content: str,
        memory_id: str | None = None,
    ) -> Memory:
        if memory_id is None:
            memory_id = self._generate_memory_id()

        if not memory_id:
            raise ValueError("Memory ID is required")

        memory = Memory(
            memory_id=memory_id,
            memory_type=memory_type,
            content=content,
            created_at=datetime.now(timezone.utc).isoformat(),
        )

        self.state.execute(
            """
            INSERT INTO memories (
                memory_id,
                memory_type,
                content,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                memory.memory_id,
                memory.memory_type,
                memory.content,
                memory.created_at,
            ),
        )

        return memory

    def recall(self, memory_id: str) -> Memory | None:
        row = self.state.fetch_one(
            """
            SELECT memory_id, memory_type, content, created_at
            FROM memories
            WHERE memory_id = ?
            """,
            (memory_id,),
        )

        if row is None:
            return None

        return Memory(
            memory_id=row[0],
            memory_type=row[1],
            content=row[2],
            created_at=row[3],
        )
    def recall_all(self) -> list[Memory]:
        rows = self.state.fetch_all(
            """
            SELECT memory_id, memory_type, content, created_at
            FROM memories
            ORDER BY created_at ASC
            """
        )

        return [
            Memory(
                memory_id=row[0],
                memory_type=row[1],
                content=row[2],
                created_at=row[3],
            )
            for row in rows
        ]
    def forget(self, memory_id: str) -> bool:
        row = self.state.fetch_one(
            """
            SELECT memory_id
            FROM memories
            WHERE memory_id = ?
            """,
            (memory_id,),
        )

        if row is None:
            return False

        self.state.execute(
            """
            DELETE FROM memories
            WHERE memory_id = ?
            """,
            (memory_id,),
        )

        return True
    def update(
        self,
        memory_id: str,
        content: str,
    ) -> bool:
        row = self.state.fetch_one(
            """
            SELECT memory_id
            FROM memories
            WHERE memory_id = ?
            """,
            (memory_id,),
        )

        if row is None:
            return False

        self.state.execute(
            """
            UPDATE memories
            SET content = ?
            WHERE memory_id = ?
            """,
            (content, memory_id),
        )

        return True