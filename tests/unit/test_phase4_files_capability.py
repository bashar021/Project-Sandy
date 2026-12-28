from pathlib import Path

import pytest

from src.sandy.cognition.context.files import (
    FileOperationError,
    FileProviderRouter,
    FileRef,
    FileService,
    LocalFileProvider,
)


def make_service(root: Path, authorize=None):
    router = FileProviderRouter()
    router.register(LocalFileProvider(root))
    return FileService(router, authorize=authorize)


def test_local_provider_supports_read_list_search_and_metadata(tmp_path: Path):
    (tmp_path / "report.md").write_text("report", encoding="utf-8")
    service = make_service(tmp_path)
    ref = FileRef("local", "report.md")
    assert service.read(ref) == b"report"
    assert service.metadata(ref).name == "report.md"
    assert [item.name for item in service.search("local", "report")] == ["report.md"]
    assert service.list("local")[0].name == "report.md"


def test_mutations_are_denied_without_exact_authorization(tmp_path: Path):
    service = make_service(tmp_path)
    with pytest.raises(FileOperationError, match="authorization"):
        service.create(FileRef("local", "new.txt"), b"no")
    assert not (tmp_path / "new.txt").exists()


def test_authorized_mutations_are_scoped_and_provider_neutral(tmp_path: Path):
    allowed = {("files.create", "new.txt"), ("files.write", "new.txt"),
               ("files.copy", "new.txt"), ("files.move", "copy.txt"),
               ("files.delete", "moved.txt")}
    service = make_service(
        tmp_path,
        authorize=lambda operation, ref: (operation, ref.file_id) in allowed,
    )
    new = FileRef("local", "new.txt")
    service.create(new, b"one")
    service.write(new, b"two")
    service.copy(new, FileRef("local", "copy.txt"))
    service.move(FileRef("local", "copy.txt"), FileRef("local", "moved.txt"))
    service.delete(FileRef("local", "moved.txt"))
    assert (tmp_path / "new.txt").read_bytes() == b"two"
    assert not (tmp_path / "moved.txt").exists()


def test_local_provider_rejects_escape_and_cross_provider_mutations(tmp_path: Path):
    service = make_service(tmp_path, authorize=lambda *_: True)
    with pytest.raises(FileOperationError, match="escapes"):
        service.read(FileRef("local", "../outside"))
    with pytest.raises(FileOperationError, match="cross-provider"):
        service.copy(FileRef("local", "a"), FileRef("remote", "b"))
