"""Persistent database state for Sandy — connection, transactions, SQLite settings."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator


# Local Phase 1 defaults:
# - foreign_keys ON for referential integrity
# - busy_timeout for brief lock waits during backup/concurrent access
# - WAL for safer concurrent readers during backup (local single-machine)
DEFAULT_BUSY_TIMEOUT_MS = 5000


class TransactionConnection:
    """Bound to a single SQLite connection for atomic multi-statement work."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def execute(
        self, query: str, parameters: tuple[Any, ...] = ()
    ) -> sqlite3.Cursor:
        return self._connection.execute(query, parameters)

    def fetch_one(
        self, query: str, parameters: tuple[Any, ...] = ()
    ) -> tuple[Any, ...] | None:
        return self._connection.execute(query, parameters).fetchone()

    def fetch_all(
        self, query: str, parameters: tuple[Any, ...] = ()
    ) -> list[tuple[Any, ...]]:
        return list(self._connection.execute(query, parameters).fetchall())

    def executescript(self, script: str) -> None:
        self._connection.executescript(script)


class SandyState:
    """Persistent database state for Sandy."""

    def __init__(
        self,
        database_path: Path,
        *,
        busy_timeout_ms: int = DEFAULT_BUSY_TIMEOUT_MS,
        enable_wal: bool = True,
    ) -> None:
        self.database_path = Path(database_path)
        self.busy_timeout_ms = max(0, busy_timeout_ms)
        self.enable_wal = enable_wal
        self._runtime_fence: Callable[[Any], None] | None = None

    def set_runtime_fence(self, fence: Callable[[Any], None] | None) -> None:
        """Set the single runtime-generation fence for durable mutations."""
        self._runtime_fence = fence

    def get_runtime_fence(self) -> Callable[[Any], None] | None:
        return self._runtime_fence

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=self.busy_timeout_ms / 1000)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(f"PRAGMA busy_timeout = {int(self.busy_timeout_ms)}")
        if self.enable_wal:
            # Best-effort; ignore if filesystem cannot use WAL.
            try:
                connection.execute("PRAGMA journal_mode = WAL")
            except sqlite3.Error:
                pass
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
            if self._runtime_fence is not None:
                self._runtime_fence(connection)
            connection.execute(query, parameters)
            if self._runtime_fence is not None:
                self._runtime_fence(connection)
            connection.commit()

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

    @contextmanager
    def transaction(self) -> Iterator[TransactionConnection]:
        """
        Atomic multi-statement transaction.

        BEGIN → yield bound connection → COMMIT on success / ROLLBACK on error.
        """
        connection = self._connect()
        try:
            connection.execute("BEGIN")
            yield TransactionConnection(connection)
            if self._runtime_fence is not None:
                self._runtime_fence(connection)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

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
