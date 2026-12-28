"""Provider-neutral Files capability with a real local provider.

Paths are provider-internal. Callers use ``FileRef`` values and operation
names; only a registered provider resolves them. Mutations require an
explicit authorization policy and are never implied by read access.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol
from uuid import uuid4


class FileOperationError(RuntimeError):
    pass


READ_OPERATIONS = frozenset({"files.list", "files.read", "files.search", "files.metadata"})
MUTATION_OPERATIONS = frozenset({"files.create", "files.write", "files.move", "files.copy", "files.delete"})


@dataclass(frozen=True)
class FileRef:
    provider_id: str
    file_id: str


@dataclass(frozen=True)
class FileMetadata:
    ref: FileRef
    name: str
    kind: str
    size_bytes: int
    modified_at: float


class FileProvider(Protocol):
    provider_id: str

    def list(self, prefix: str = "") -> list[FileMetadata]: ...
    def read(self, file_id: str) -> bytes: ...
    def search(self, query: str) -> list[FileMetadata]: ...
    def metadata(self, file_id: str) -> FileMetadata: ...
    def create(self, file_id: str, content: bytes) -> FileMetadata: ...
    def write(self, file_id: str, content: bytes) -> FileMetadata: ...
    def move(self, file_id: str, destination_id: str) -> FileMetadata: ...
    def copy(self, file_id: str, destination_id: str) -> FileMetadata: ...
    def delete(self, file_id: str) -> None: ...


class FileProviderRouter:
    def __init__(self) -> None:
        self._providers: dict[str, FileProvider] = {}

    def register(self, provider: FileProvider) -> None:
        if not provider.provider_id.strip():
            raise FileOperationError("provider_id is required")
        self._providers[provider.provider_id] = provider

    def get(self, provider_id: str) -> FileProvider:
        try:
            return self._providers[provider_id]
        except KeyError as exc:
            raise FileOperationError(f"file provider is unavailable: {provider_id}") from exc


class FileService:
    def __init__(self, router: FileProviderRouter, authorize: Callable[[str, FileRef], bool] | None = None) -> None:
        self.router = router
        self.authorize = authorize or (lambda _operation, _ref: False)

    def _provider(self, ref: FileRef) -> FileProvider:
        return self.router.get(ref.provider_id)

    def _check(self, operation: str, ref: FileRef) -> FileProvider:
        if operation not in READ_OPERATIONS | MUTATION_OPERATIONS:
            raise FileOperationError("unsupported file operation")
        if operation in MUTATION_OPERATIONS and not self.authorize(operation, ref):
            raise FileOperationError("file mutation requires explicit authorization")
        return self._provider(ref)

    def list(self, provider_id: str, prefix: str = "") -> list[FileMetadata]:
        return self.router.get(provider_id).list(prefix)

    def read(self, ref: FileRef) -> bytes:
        return self._check("files.read", ref).read(ref.file_id)

    def search(self, provider_id: str, query: str) -> list[FileMetadata]:
        return self.router.get(provider_id).search(query)

    def metadata(self, ref: FileRef) -> FileMetadata:
        return self._check("files.metadata", ref).metadata(ref.file_id)

    def create(self, ref: FileRef, content: bytes) -> FileMetadata:
        return self._check("files.create", ref).create(ref.file_id, content)

    def write(self, ref: FileRef, content: bytes) -> FileMetadata:
        return self._check("files.write", ref).write(ref.file_id, content)

    def move(self, ref: FileRef, destination: FileRef) -> FileMetadata:
        if ref.provider_id != destination.provider_id:
            raise FileOperationError("cross-provider move is not supported")
        return self._check("files.move", ref).move(ref.file_id, destination.file_id)

    def copy(self, ref: FileRef, destination: FileRef) -> FileMetadata:
        if ref.provider_id != destination.provider_id:
            raise FileOperationError("cross-provider copy is not supported")
        return self._check("files.copy", ref).copy(ref.file_id, destination.file_id)

    def delete(self, ref: FileRef) -> None:
        self._check("files.delete", ref).delete(ref.file_id)


class LocalFileProvider:
    """Real local provider constrained to one explicitly allowed root."""

    provider_id = "local"

    def __init__(self, root: str | Path) -> None:
        candidate = Path(root).expanduser()
        if not candidate.is_absolute():
            raise FileOperationError("local root must be absolute")
        self.root = candidate.resolve(strict=True)
        if not self.root.is_dir():
            raise FileOperationError("local root must be a directory")

    def _path(self, file_id: str, *, allow_missing: bool = False) -> Path:
        candidate = Path(file_id)
        if candidate.is_absolute() or any(part == ".." for part in candidate.parts):
            raise FileOperationError("file reference escapes the provider root")
        path = (self.root / candidate).resolve(strict=not allow_missing)
        try:
            path.relative_to(self.root)
        except ValueError as exc:
            raise FileOperationError("file reference escapes the provider root") from exc
        return path

    def _metadata(self, path: Path) -> FileMetadata:
        stat = path.stat()
        return FileMetadata(FileRef(self.provider_id, str(path.relative_to(self.root))), path.name,
                            "directory" if path.is_dir() else "file", stat.st_size, stat.st_mtime)

    def list(self, prefix: str = "") -> list[FileMetadata]:
        base = self._path(prefix) if prefix else self.root
        return [self._metadata(item) for item in sorted(base.iterdir(), key=lambda item: str(item))]

    def read(self, file_id: str) -> bytes:
        path = self._path(file_id)
        if not path.is_file():
            raise FileOperationError("file is not readable")
        return path.read_bytes()

    def search(self, query: str) -> list[FileMetadata]:
        if not query.strip():
            raise FileOperationError("search query is required")
        return [self._metadata(item) for item in sorted(self.root.rglob("*"))
                if item.is_file() and query.casefold() in item.name.casefold()]

    def metadata(self, file_id: str) -> FileMetadata:
        return self._metadata(self._path(file_id))

    def create(self, file_id: str, content: bytes) -> FileMetadata:
        path = self._path(file_id, allow_missing=True)
        if path.exists():
            raise FileOperationError("file already exists")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return self._metadata(path)

    def write(self, file_id: str, content: bytes) -> FileMetadata:
        path = self._path(file_id)
        if not path.is_file():
            raise FileOperationError("file is not writable")
        path.write_bytes(content)
        return self._metadata(path)

    def move(self, file_id: str, destination_id: str) -> FileMetadata:
        source, destination = self._path(file_id), self._path(destination_id, allow_missing=True)
        if destination.exists():
            raise FileOperationError("destination already exists")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(destination))
        return self._metadata(destination)

    def copy(self, file_id: str, destination_id: str) -> FileMetadata:
        source, destination = self._path(file_id), self._path(destination_id, allow_missing=True)
        if destination.exists():
            raise FileOperationError("destination already exists")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        return self._metadata(destination)

    def delete(self, file_id: str) -> None:
        path = self._path(file_id)
        if path.is_dir():
            raise FileOperationError("directory deletion is not supported")
        path.unlink()
