import hashlib
import json
from pathlib import PurePosixPath

import pytest

from codeshot.parsers import (
    JsonSnapshotParser,
    PlainSnapshotParser,
    SnapshotParseError,
    UnsupportedSnapshotFormatError,
    XmlSnapshotParser,
    detect_snapshot_format,
)
from codeshot.snapshot import DirectoryEntry, ErrorEntry, FileEntry, SkippedEntry


def test_detect_snapshot_format_plain(tmp_path):
    snapshot = tmp_path / "snapshot.txt"
    snapshot.write_text("# Project snapshot: demo\n", encoding="utf-8")

    assert detect_snapshot_format(snapshot) == "plain"


def test_detect_snapshot_format_json(tmp_path):
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text('{"entries": []}', encoding="utf-8")

    assert detect_snapshot_format(snapshot) == "json"


def test_detect_snapshot_format_xml(tmp_path):
    snapshot = tmp_path / "snapshot.xml"
    snapshot.write_text('<?xml version="1.0"?><project />', encoding="utf-8")

    assert detect_snapshot_format(snapshot) == "xml"


def test_detect_snapshot_format_markdown_is_unsupported(tmp_path):
    snapshot = tmp_path / "snapshot.md"
    snapshot.write_text("# Project: `demo`\n", encoding="utf-8")

    with pytest.raises(UnsupportedSnapshotFormatError, match="Markdown"):
        detect_snapshot_format(snapshot)


def test_detect_snapshot_format_empty_file(tmp_path):
    snapshot = tmp_path / "empty.txt"
    snapshot.write_text("", encoding="utf-8")

    with pytest.raises(UnsupportedSnapshotFormatError, match="empty"):
        detect_snapshot_format(snapshot)


def test_detect_snapshot_format_unknown_text(tmp_path):
    snapshot = tmp_path / "unknown.txt"
    snapshot.write_text("not a CodeShot snapshot\n", encoding="utf-8")

    with pytest.raises(UnsupportedSnapshotFormatError, match="Unsupported"):
        detect_snapshot_format(snapshot)


def test_plain_parser_valid_snapshot(tmp_path):
    content = "print('hello')\n"
    sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
    snapshot = tmp_path / "snapshot.txt"
    snapshot.write_text(
        f"""# Project snapshot: demo

===== DIRECTORY: src =====

----- FILE: src/main.py -----
Size: {len(content.encode("utf-8"))} bytes | Mtime: 123.4 | SHA256: {sha256}

{content}----- END FILE: src/main.py -----

----- SKIPPED LARGE FILE: large.bin -----
""",
        encoding="utf-8",
    )

    document = PlainSnapshotParser().parse(snapshot)

    assert document.project_name == "demo"
    assert document.format_name == "plain"
    assert isinstance(document.entries[0], DirectoryEntry)
    assert isinstance(document.entries[1], FileEntry)
    assert document.entries[1].path == PurePosixPath("src/main.py")
    assert document.entries[1].content == content
    assert document.entries[1].metadata.sha256 == sha256
    assert isinstance(document.entries[2], SkippedEntry)
    assert document.entries[2].reason == "large"


def test_plain_parser_rejects_missing_end_marker(tmp_path):
    snapshot = tmp_path / "snapshot.txt"
    snapshot.write_text(
        """# Project snapshot: demo

----- FILE: src/main.py -----
Size: 4 bytes | Mtime: 1.0 | SHA256: abcdef

pass
""",
        encoding="utf-8",
    )

    with pytest.raises(SnapshotParseError, match="no end marker"):
        PlainSnapshotParser().parse(snapshot)


def test_plain_parser_rejects_malformed_metadata(tmp_path):
    snapshot = tmp_path / "snapshot.txt"
    snapshot.write_text(
        """# Project snapshot: demo

----- FILE: src/main.py -----
Size: not-a-number bytes | Mtime: 1.0 | SHA256: abcdef

pass
----- END FILE: src/main.py -----
""",
        encoding="utf-8",
    )

    with pytest.raises(SnapshotParseError, match="Malformed plain metadata"):
        PlainSnapshotParser().parse(snapshot)


def test_json_parser_valid_entries(tmp_path):
    content = "hello\n"
    sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "project": "demo",
                "entries": [
                    {"type": "directory", "path": "src"},
                    {
                        "type": "file",
                        "path": "src/main.py",
                        "content": content,
                        "metadata": {"size": len(content), "mtime": 1.0, "sha256": sha256},
                    },
                    {"type": "skipped", "path": "large.bin", "reason": "large"},
                    {"type": "error", "path": "broken.txt", "error": "could not read"},
                ],
            }
        ),
        encoding="utf-8",
    )

    document = JsonSnapshotParser().parse(snapshot)

    assert document.project_name == "demo"
    assert document.format_name == "json"
    assert isinstance(document.entries[0], DirectoryEntry)
    assert isinstance(document.entries[1], FileEntry)
    assert document.entries[1].metadata.sha256 == sha256
    assert isinstance(document.entries[2], SkippedEntry)
    assert isinstance(document.entries[3], ErrorEntry)
    assert document.entries[3].message == "could not read"


def test_json_parser_accepts_legacy_snapshot_without_schema_version(tmp_path):
    snapshot = tmp_path / "legacy.json"
    snapshot.write_text(
        json.dumps({"project": "demo", "entries": [{"type": "directory", "path": "src"}]}),
        encoding="utf-8",
    )

    document = JsonSnapshotParser().parse(snapshot)

    assert document.format_name == "json"
    assert isinstance(document.entries[0], DirectoryEntry)


def test_json_parser_rejects_missing_entries(tmp_path):
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(json.dumps({"schema_version": 1, "project": "demo"}), encoding="utf-8")

    with pytest.raises(SnapshotParseError, match="entries"):
        JsonSnapshotParser().parse(snapshot)


def test_json_parser_rejects_malformed_json(tmp_path):
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text("{", encoding="utf-8")

    with pytest.raises(SnapshotParseError, match="Malformed JSON"):
        JsonSnapshotParser().parse(snapshot)


def test_json_parser_rejects_unknown_entry_type(tmp_path):
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps({"schema_version": 1, "entries": [{"type": "unknown", "path": "x"}]}),
        encoding="utf-8",
    )

    with pytest.raises(SnapshotParseError, match="Unknown JSON entry type"):
        JsonSnapshotParser().parse(snapshot)


def test_json_parser_rejects_invalid_metadata_hash(tmp_path):
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "entries": [
                    {
                        "type": "file",
                        "path": "a.txt",
                        "content": "hello",
                        "metadata": {"sha256": "not-a-sha"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(SnapshotParseError, match="64-character"):
        JsonSnapshotParser().parse(snapshot)


def test_xml_parser_valid_special_character_content(tmp_path):
    content = "a < b & c > d\ncontains ]]>\n"
    sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
    snapshot = tmp_path / "snapshot.xml"
    snapshot.write_text(
        f"""<?xml version="1.0" encoding="UTF-8"?>
<project name="demo &amp; docs" schema_version="1">
  <directory path="src" />
  <file path="src/app&amp;main.py" size="{len(content)}" mtime="1.0" sha256="{sha256}">a &lt; b &amp; c &gt; d
contains ]]&gt;
</file>
</project>
""",
        encoding="utf-8",
    )

    document = XmlSnapshotParser().parse(snapshot)

    assert document.project_name == "demo & docs"
    assert isinstance(document.entries[0], DirectoryEntry)
    assert isinstance(document.entries[1], FileEntry)
    assert document.entries[1].path == PurePosixPath("src/app&main.py")
    assert document.entries[1].content == content
    assert document.entries[1].metadata.sha256 == sha256


def test_xml_parser_rejects_malformed_xml(tmp_path):
    snapshot = tmp_path / "snapshot.xml"
    snapshot.write_text("<project>", encoding="utf-8")

    with pytest.raises(SnapshotParseError, match="Malformed XML"):
        XmlSnapshotParser().parse(snapshot)


def test_xml_parser_rejects_unknown_child(tmp_path):
    snapshot = tmp_path / "snapshot.xml"
    snapshot.write_text(
        '<project schema_version="1"><unknown path="x" /></project>',
        encoding="utf-8",
    )

    with pytest.raises(SnapshotParseError, match="Unknown XML"):
        XmlSnapshotParser().parse(snapshot)


def test_xml_parser_rejects_missing_path(tmp_path):
    snapshot = tmp_path / "snapshot.xml"
    snapshot.write_text(
        '<project schema_version="1"><file>content</file></project>',
        encoding="utf-8",
    )

    with pytest.raises(SnapshotParseError, match="requires 'path'"):
        XmlSnapshotParser().parse(snapshot)
