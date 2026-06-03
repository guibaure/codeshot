import hashlib
import json
from pathlib import Path

import pytest

from codeshot.restorer import (
    RestoreIntegrityError,
    RestoreOptions,
    SecurityError,
    is_safe_path,
    restore_project,
)


def test_is_safe_path(tmp_path):
    base = tmp_path / "base"
    base.mkdir()

    assert is_safe_path(base, base / "file.txt") is True
    assert is_safe_path(base, base / "dir" / "file.txt") is True

    assert is_safe_path(base, base.parent / "other.txt") is False
    assert is_safe_path(base, base / ".." / "other.txt") is False
    assert is_safe_path(base, Path("/etc/passwd")) is False


def test_restore_project_plain_snapshot(tmp_path):
    snapshot_file = tmp_path / "snapshot.txt"
    snapshot_content = """# Project snapshot: dummy

===== DIRECTORY: src =====

----- FILE: src/main.py -----
Size: 42 bytes | Mtime: 12345.6 | SHA256: abcdef

def main():
    pass
----- END FILE: src/main.py -----

----- FILE: README.md -----
Size: 10 bytes | Mtime: 12345.6 | SHA256: 123456

# Readme
----- END FILE: README.md -----
"""
    snapshot_file.write_text(snapshot_content, encoding="utf-8")

    output_dir = tmp_path / "restored"
    result = restore_project(snapshot_file, output_dir)

    assert result.files_written == 2
    assert result.directories_created == 1
    assert (output_dir / "src" / "main.py").exists()
    assert (output_dir / "src" / "main.py").read_text(encoding="utf-8") == (
        "def main():\n    pass\n"
    )
    assert (output_dir / "README.md").exists()
    assert (output_dir / "README.md").read_text(encoding="utf-8") == "# Readme\n"


def test_restore_project_path_traversal(tmp_path):
    snapshot_file = tmp_path / "snapshot_evil.txt"
    snapshot_content = """# Project snapshot: evil

----- FILE: ../evil.txt -----
Size: 42 bytes | Mtime: 12345.6 | SHA256: abcdef

evil content
----- END FILE: ../evil.txt -----
"""
    snapshot_file.write_text(snapshot_content, encoding="utf-8")

    output_dir = tmp_path / "restored"

    with pytest.raises(SecurityError, match="Unsafe restore path|Path traversal"):
        restore_project(snapshot_file, output_dir)

    assert not output_dir.exists()
    assert not (tmp_path / "evil.txt").exists()


def test_restore_project_rejects_json_path_traversal_before_writing(tmp_path):
    snapshot_file = tmp_path / "snapshot.json"
    safe_content = "safe\n"
    snapshot_file.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "entries": [
                    {
                        "type": "file",
                        "path": "safe.txt",
                        "content": safe_content,
                        "metadata": {"sha256": hashlib.sha256(safe_content.encode()).hexdigest()},
                    },
                    {"type": "file", "path": "../evil.txt", "content": "evil\n"},
                ],
            }
        ),
        encoding="utf-8",
    )

    output_dir = tmp_path / "restored"

    with pytest.raises(SecurityError):
        restore_project(snapshot_file, output_dir, RestoreOptions(format_name="json"))

    assert not output_dir.exists()
    assert not (tmp_path / "evil.txt").exists()


def test_restore_project_rejects_xml_absolute_path_before_writing(tmp_path):
    snapshot_file = tmp_path / "snapshot.xml"
    snapshot_file.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<project schema_version="1">
  <file path="/etc/passwd">evil</file>
</project>
""",
        encoding="utf-8",
    )

    output_dir = tmp_path / "restored"

    with pytest.raises(SecurityError, match="Absolute"):
        restore_project(snapshot_file, output_dir, RestoreOptions(format_name="xml"))

    assert not output_dir.exists()


def test_restore_project_rejects_hash_mismatch_before_writing(tmp_path):
    snapshot_file = tmp_path / "snapshot.json"
    snapshot_file.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "entries": [
                    {
                        "type": "file",
                        "path": "safe.txt",
                        "content": "safe\n",
                        "metadata": {"sha256": "0" * 64},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    output_dir = tmp_path / "restored"

    with pytest.raises(RestoreIntegrityError, match="SHA-256 mismatch"):
        restore_project(snapshot_file, output_dir, RestoreOptions(format_name="json"))

    assert not output_dir.exists()


def test_restore_project_can_disable_overwrite(tmp_path):
    content = "new\n"
    sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
    snapshot_file = tmp_path / "snapshot.json"
    snapshot_file.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "entries": [
                    {
                        "type": "file",
                        "path": "README.md",
                        "content": content,
                        "metadata": {"sha256": sha256},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    output_dir = tmp_path / "restored"
    output_dir.mkdir()
    (output_dir / "README.md").write_text("existing\n", encoding="utf-8")

    with pytest.raises(FileExistsError):
        restore_project(
            snapshot_file,
            output_dir,
            RestoreOptions(format_name="json", overwrite=False),
        )

    assert (output_dir / "README.md").read_text(encoding="utf-8") == "existing\n"
