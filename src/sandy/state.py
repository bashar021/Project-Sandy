import sqlite3
from pathlib import Path
from typing import Any


class SandyState:
    """Persistent database state for Sandy."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS system_state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )

    def execute(
        self,
        query: str,
        parameters: tuple[Any, ...] = (),
    ) -> None:
        with self._connect() as connection:
            connection.execute(query, parameters)

    def fetch_one(
        self,
        query: str,
        parameters: tuple[Any, ...] = (),
    ) -> tuple[Any, ...] | None:
        with self._connect() as connection:
            return connection.execute(
                query,
                parameters,
            ).fetchone()

    def fetch_all(
        self,
        query: str,
        parameters: tuple[Any, ...] = (),
    ) -> list[tuple[Any, ...]]:
        with self._connect() as connection:
            return connection.execute(
                query,
                parameters,
            ).fetchall()

    def set(self, key: str, value: str) -> None:
        self.execute(
            """
            INSERT INTO system_state (key, value)
            VALUES (?, ?)
            ON CONFLICT(key)
            DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )

    def get(self, key: str) -> str | None:
        row = self.fetch_one(
            "SELECT value FROM system_state WHERE key = ?",
            (key,),
        )

        return row[0] if row else None
