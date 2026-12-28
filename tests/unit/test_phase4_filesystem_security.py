from pathlib import Path

import pytest

from src.sandy.cognition.context.filesystem import (
    FilesystemObservationError,
    ReadOnlyFilesystemProvider,
)


def test_filesystem_provider_reports_metadata_only(kernel, tmp_path: Path):
    root = tmp_path / "allowed"
    root.mkdir()
    file_path = root / "notes.md"
    file_path.write_text("private content", encoding="utf-8")
    provider = ReadOnlyFilesystemProvider(kernel.context_domains)
    provider.allow_root(root_id="workspace", path=root, scope=kernel.identity.identity_id)
    observation = provider.inspect(
        root_id="workspace", relative_path="notes.md",
        observed_at="2026-10-07T10:00:00+05:30",
    )
    assert observation.value["kind"] == "file"
    assert "content" not in observation.value
    assert file_path.read_text(encoding="utf-8") == "private content"


def test_filesystem_provider_rejects_traversal_and_symlink_escape(kernel, tmp_path: Path):
    root = tmp_path / "allowed"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    (root / "escape").symlink_to(outside)
    provider = ReadOnlyFilesystemProvider(kernel.context_domains)
    provider.allow_root(root_id="workspace", path=root, scope=kernel.identity.identity_id)
    with pytest.raises(FilesystemObservationError):
        provider.inspect(root_id="workspace", relative_path="../outside.txt", observed_at="2026-10-07T10:00:00+05:30")
    with pytest.raises(FilesystemObservationError):
        provider.inspect(root_id="workspace", relative_path="escape", observed_at="2026-10-07T10:00:00+05:30")


def test_filesystem_provider_does_not_mutate_or_execute(kernel, tmp_path: Path):
    root = tmp_path / "allowed"
    root.mkdir()
    script = root / "run.sh"
    script.write_text("touch SHOULD_NOT_EXIST", encoding="utf-8")
    before = script.stat().st_mtime_ns
    provider = ReadOnlyFilesystemProvider(kernel.context_domains)
    provider.allow_root(root_id="workspace", path=root, scope=kernel.identity.identity_id)
    provider.inspect(root_id="workspace", relative_path="run.sh", observed_at="2026-10-07T10:00:00+05:30")
    assert script.stat().st_mtime_ns == before
    assert not (root / "SHOULD_NOT_EXIST").exists()
