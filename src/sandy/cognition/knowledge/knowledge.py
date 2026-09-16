from dataclasses import dataclass
from datetime import datetime, timezone
from src.sandy.infrastructure.persistence.state import SandyState

@dataclass
class Knowledge:
    """A piece of structured personal knowledge known by Sandy."""

    knowledge_id: str
    knowledge_type: str
    subject: str
    content: str
    created_at: str
    updated_at: str


def create_knowledge(
    knowledge_id: str,
    knowledge_type: str,
    subject: str,
    content: str,
) -> Knowledge:
    now = datetime.now(timezone.utc).isoformat()

    return Knowledge(
        knowledge_id=knowledge_id,
        knowledge_type=knowledge_type,
        subject=subject,
        content=content,
        created_at=now,
        updated_at=now,
    )


class KnowledgeStore:
    """Stores and retrieves Sandy's structured knowledge."""

    def __init__(self, state: SandyState) -> None:
        self.state = state

    def initialize(self) -> None:
        self.state.execute(
            """
            CREATE TABLE IF NOT EXISTS knowledge (
                knowledge_id TEXT PRIMARY KEY,
                knowledge_type TEXT NOT NULL,
                subject TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
    def remember(
            self,
            knowledge: Knowledge,
        ) -> Knowledge:
            self.state.execute(
                """
                INSERT INTO knowledge (
                    knowledge_id,
                    knowledge_type,
                    subject,
                    content,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    knowledge.knowledge_id,
                    knowledge.knowledge_type,
                    knowledge.subject,
                    knowledge.content,
                    knowledge.created_at,
                    knowledge.updated_at
                ),
            )

            return knowledge

    def recall(self, knowledge_id: str) -> Knowledge | None:
        row = self.state.fetch_one(
            """
            SELECT
                knowledge_id,
                knowledge_type,
                subject,
                content,
                created_at,
                updated_at
            FROM knowledge
            WHERE knowledge_id = ?
            """,
            (knowledge_id,),
        )

        if row is None:
            return None

        return Knowledge(
            knowledge_id=row[0],
            knowledge_type=row[1],
            subject=row[2],
            content=row[3],
            created_at=row[4],
            updated_at=row[5]
        )


    def recall_all(self) -> list[Knowledge]:
        rows = self.state.fetch_all(
            """
            SELECT
                knowledge_id,
                knowledge_type,
                subject,
                content,
                created_at,
                updated_at
            FROM knowledge
            ORDER BY created_at ASC
            """
        )

        return [
            Knowledge(
                knowledge_id=row[0],
                knowledge_type=row[1],
                subject=row[2],
                content=row[3],
                created_at=row[4],
                updated_at=row[5],
            )
            for row in rows
        ]


    def forget(self, knowledge_id: str) -> bool:
        row = self.state.fetch_one(
            """
            SELECT knowledge_id
            FROM knowledge
            WHERE knowledge_id = ?
            """,
            (knowledge_id,),
        )

        if row is None:
            return False

        self.state.execute(
            """
            DELETE FROM knowledge
            WHERE knowledge_id = ?
            """,
            (knowledge_id,),
        )

        return True

    def update(
        self,
        knowledge_id: str,
        content: str,
    ) -> bool:
        row = self.state.fetch_one(
            """
            SELECT knowledge_id
            FROM knowledge
            WHERE knowledge_id = ?
            """,
            (knowledge_id,),
        )

        if row is None:
            return False

        updated_at = datetime.now(timezone.utc).isoformat()

        self.state.execute(
            """
            UPDATE knowledge
            SET content = ?, updated_at = ?
            WHERE knowledge_id = ?
            """,
            (content, updated_at, knowledge_id),
        )

        return True