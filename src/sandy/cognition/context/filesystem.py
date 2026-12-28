"""Read-only, scope-bound filesystem observations for Phase 4.

This provider reports file metadata only. It never reads file contents, runs
files, follows a symlink outside an allowed root, or mutates the filesystem.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .domains import ContextDomain, ContextDomainService, DomainObservation
from .observations import ContextObservationError, Observation


class FilesystemObservationError(ContextObservationError):
    """Raised when a filesystem observation request is unsafe or invalid."""


@dataclass(frozen=True)
class FilesystemRoot:
    root_id: str
    path: Path
    scope: str

    def __post_init__(self) -> None:
        if not self.root_id.strip() or not self.scope.strip():
            raise FilesystemObservationError("root_id and scope are required")
        if not self.path.is_absolute():
            raise FilesystemObservationError("filesystem root must be absolute")


class ReadOnlyFilesystemProvider:
    """Inspect explicitly allowed filesystem roots without side effects."""

    def __init__(self, domains: ContextDomainService, *, source_id: str = "filesystem") -> None:
        self.domains = domains
        self.source_id = source_id
        self._roots: dict[str, FilesystemRoot] = {}

    def allow_root(self, *, root_id: str, path: str | Path, scope: str) -> FilesystemRoot:
        candidate = Path(path).expanduser()
        if not candidate.is_absolute():
            raise FilesystemObservationError("filesystem root must be absolute")
        try:
            resolved = candidate.resolve(strict=True)
        except OSError as exc:
            raise FilesystemObservationError("filesystem root is unavailable") from exc
        if not resolved.is_dir():
            raise FilesystemObservationError("filesystem root must be a directory")
        root = FilesystemRoot(root_id, resolved, scope)
        self._roots[root_id] = root
        return root

    def inspect(self, *, root_id: str, relative_path: str, observed_at: str) -> Observation:
        root = self._roots.get(root_id)
        if root is None:
            raise FilesystemObservationError("filesystem root is not registered")
        if not relative_path or Path(relative_path).is_absolute():
            raise FilesystemObservationError("path must be a non-empty relative path")
        requested = Path(relative_path)
        if any(part == ".." for part in requested.parts):
            raise FilesystemObservationError("parent traversal is not allowed")
        target = (root.path / requested)
        try:
            resolved = target.resolve(strict=True)
        except OSError as exc:
            raise FilesystemObservationError("filesystem target is unavailable") from exc
        try:
            resolved.relative_to(root.path)
        except ValueError as exc:
            raise FilesystemObservationError("target escapes the allowed root") from exc
        try:
            stat = resolved.stat()
        except OSError as exc:
            raise FilesystemObservationError("filesystem metadata is unavailable") from exc
        value: dict[str, Any] = {
            "root_id": root.root_id,
            "relative_path": str(resolved.relative_to(root.path)),
            "kind": "directory" if resolved.is_dir() else "file",
            "size_bytes": stat.st_size,
            "modified_at": stat.st_mtime,
            "read_only_observation": True,
        }
        return self.domains.record(
            source_id=self.source_id,
            event=DomainObservation(
                domain=ContextDomain.INFORMATION,
                subject=f"filesystem:{root.root_id}",
                predicate="active_resource",
                value=value,
                observed_at=observed_at,
                scope=root.scope,
                confidence=1.0,
                provenance={"provider": "filesystem", "operation": "metadata"},
            ),
        )
