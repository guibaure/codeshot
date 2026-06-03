import argparse
import io
import json
import runpy
import sys
from pathlib import Path, PurePosixPath

import pytest

import codeshot.restorer as restorer_module
from codeshot import cli
from codeshot.filters import IgnoreFilter, is_probably_text_file
from codeshot.flattener import flatten_project
from codeshot.formats import (
    JsonFormatter,
    MarkdownFormatter,
    PlainFormatter,
    XmlFormatter,
)
from codeshot.parsers import (
    JsonSnapshotParser,
    PlainSnapshotParser,
    SnapshotParseError,
    XmlSnapshotParser,
    detect_snapshot_format,
)
from codeshot.restorer import RestoreOptions, SecurityError, is_safe_path, restore_project
from codeshot.snapshot import FileMetadata, SnapshotDocument


def test_cli_no_arguments_prints_help(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["codeshot"])

    with pytest.raises(SystemExit) as excinfo:
        cli.parse_arguments()

    captured = capsys.readouterr()
    assert excinfo.value.code == 0
    assert "usage:" in captured.out


def test_cli_main_handles_known_error(tmp_path, capsys):
    missing_dir = tmp_path / "missing"

    with pytest.raises(SystemExit) as excinfo:
        cli.main(["flatten", str(missing_dir), "--output", str(tmp_path / "snapshot.txt")])

    captured = capsys.readouterr()
    assert excinfo.value.code == 1
    assert "Input directory does not exist" in captured.err


def test_cli_main_handles_unexpected_error(monkeypatch, capsys):
    def raise_unexpected(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "flatten_project", raise_unexpected)

    with pytest.raises(SystemExit) as excinfo:
        cli.main(["flatten", ".", "--output", "snapshot.txt"])

    captured = capsys.readouterr()
    assert excinfo.value.code == 1
    assert "Unexpected error: boom" in captured.err


def test_cli_main_with_unknown_parsed_command(monkeypatch):
    monkeypatch.setattr(
        cli,
        "parse_arguments",
        lambda _argv=None: argparse.Namespace(command="unknown"),
    )

    cli.main([])


def test_cli_module_entrypoint(monkeypatch, tmp_path, capsys):
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / "README.md").write_text("# Demo\n", encoding="utf-8")
    snapshot_file = tmp_path / "snapshot.txt"
    monkeypatch.setattr(
        sys,
        "argv",
        ["codeshot", "flatten", str(project_dir), "--output", str(snapshot_file)],
    )

    with pytest.warns(RuntimeWarning, match="codeshot.cli"):
        runpy.run_module("codeshot.cli", run_name="__main__")

    captured = capsys.readouterr()
    assert "Successfully flattened" in captured.out


def test_ignore_filter_ignores_unreadable_gitignore(monkeypatch, tmp_path):
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    gitignore = project_dir / ".gitignore"
    gitignore.write_text("ignored.txt\n", encoding="utf-8")

    original_read_text = Path.read_text

    def raise_for_gitignore(path, *args, **kwargs):
        if path == gitignore:
            raise OSError("cannot read")
        return original_read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", raise_for_gitignore)

    ignore_filter = IgnoreFilter(project_dir, [])

    assert ignore_filter.should_ignore(project_dir / "ignored.txt") is False


def test_ignore_filter_path_outside_root_and_root_path(tmp_path):
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    ignore_filter = IgnoreFilter(project_dir, [])

    assert ignore_filter.should_ignore(tmp_path / "outside.txt") is False
    assert ignore_filter.should_ignore(project_dir) is False


def test_is_probably_text_file_returns_true_for_missing_and_empty_files(tmp_path):
    missing_file = tmp_path / "missing.txt"
    empty_file = tmp_path / "empty.txt"
    empty_file.write_text("", encoding="utf-8")

    assert is_probably_text_file(missing_file) is True
    assert is_probably_text_file(empty_file) is True


def test_flatten_project_rejects_missing_and_non_directory_input(tmp_path):
    output_file = tmp_path / "snapshot.txt"
    missing_dir = tmp_path / "missing"
    regular_file = tmp_path / "file.txt"
    regular_file.write_text("content\n", encoding="utf-8")

    with pytest.raises(FileNotFoundError):
        flatten_project(
            missing_dir,
            output_file,
            IgnoreFilter(tmp_path, []),
            PlainFormatter(),
        )

    with pytest.raises(NotADirectoryError):
        flatten_project(
            regular_file,
            output_file,
            IgnoreFilter(tmp_path, []),
            PlainFormatter(),
        )


def test_flatten_project_skips_non_file_paths(tmp_path):
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    broken_link = project_dir / "broken-link"
    broken_link.symlink_to(project_dir / "missing-target")
    output_file = tmp_path / "snapshot.txt"

    flatten_project(project_dir, output_file, IgnoreFilter(project_dir, []), PlainFormatter())

    assert "broken-link" not in output_file.read_text(encoding="utf-8")


def test_flatten_project_records_decode_and_read_errors(monkeypatch, tmp_path):
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    decode_error_file = project_dir / "decode.txt"
    decode_error_file.write_bytes((b"a" * 2048) + b"\xff")
    read_error_file = project_dir / "read.txt"
    read_error_file.write_text("readable prefix\n", encoding="utf-8")
    output_file = tmp_path / "snapshot.txt"

    original_read_text = Path.read_text

    def raise_for_read_error(path, *args, **kwargs):
        if path == read_error_file:
            raise OSError("permission denied")
        return original_read_text(path, *args, **kwargs)

    monkeypatch.setattr("codeshot.flattener.is_probably_text_file", lambda _path: True)
    monkeypatch.setattr(Path, "read_text", raise_for_read_error)

    flatten_project(project_dir, output_file, IgnoreFilter(project_dir, []), PlainFormatter())

    content = output_file.read_text(encoding="utf-8")
    assert "[Could not decode file as UTF-8]" in content
    assert "[Could not read file: permission denied]" in content


def test_plain_formatter_branches_and_error_output():
    output = io.StringIO()
    formatter = PlainFormatter()
    metadata = FileMetadata(size=4, mtime=1.0, sha256="a" * 64)

    formatter.format_file(output, Path("no-newline.txt"), "data", metadata)
    formatter.format_error(output, Path("error.txt"), "failed")

    content = output.getvalue()
    assert "data\n----- END FILE: no-newline.txt -----" in content
    assert "[failed]" in content


def test_markdown_formatter_outputs_all_entry_types():
    output = io.StringIO()
    formatter = MarkdownFormatter()
    metadata = FileMetadata(size=4, mtime=1.0, sha256="a" * 64)

    formatter.start_project(output, "demo")
    formatter.format_directory(output, Path("src"))
    formatter.format_file(output, Path("src/app.unknown"), "```nested```\nno newline", metadata)
    formatter.format_file(output, Path("src/with_newline.py"), "print('ok')\n", metadata)
    formatter.format_skipped(output, Path("large.bin"), "large")
    formatter.format_error(output, Path("broken.txt"), "failed")
    formatter.end_project(output)

    content = output.getvalue()
    assert "# Project: `demo`" in content
    assert "## Directory: `src`" in content
    assert "````unknown" in content
    assert "```python\nprint('ok')\n```\n" in content
    assert "> **Skipped:** large" in content
    assert "> **Error:** failed" in content


def test_json_formatter_error_entry():
    output = io.StringIO()
    formatter = JsonFormatter()

    formatter.start_project(output, "demo")
    formatter.format_error(output, Path("broken.txt"), "failed")
    formatter.end_project(output)

    document = json.loads(output.getvalue())
    assert document["entries"] == [
        {"type": "error", "path": "broken.txt", "message": "failed"}
    ]


def test_xml_formatter_skipped_and_error_entries():
    output = io.StringIO()
    formatter = XmlFormatter()

    formatter.start_project(output, 'demo "docs"')
    formatter.format_skipped(output, Path("large&file.txt"), "too <large>")
    formatter.format_error(output, Path("broken.txt"), "a < b & c")
    formatter.end_project(output)

    content = output.getvalue()
    assert 'name=\'demo "docs"\'' in content
    assert "large&amp;file.txt" in content
    assert "too &lt;large&gt;" in content
    assert "a &lt; b &amp; c" in content


def test_detect_snapshot_format_wraps_read_errors(monkeypatch, tmp_path):
    snapshot = tmp_path / "snapshot.txt"
    snapshot.write_text("content\n", encoding="utf-8")

    def raise_read_error(*_args, **_kwargs):
        raise OSError("cannot read")

    monkeypatch.setattr(Path, "read_text", raise_read_error)

    with pytest.raises(SnapshotParseError, match="Could not read"):
        detect_snapshot_format(snapshot)


def test_plain_parser_rejects_empty_and_malformed_markers(tmp_path):
    empty_snapshot = tmp_path / "empty.txt"
    empty_snapshot.write_text("", encoding="utf-8")
    malformed_file_snapshot = tmp_path / "malformed-file.txt"
    malformed_file_snapshot.write_text(
        "# Project snapshot: demo\n\n----- FILE broken -----\n",
        encoding="utf-8",
    )
    empty_marker_snapshot = tmp_path / "empty-marker.txt"
    empty_marker_snapshot.write_text(
        "# Project snapshot: demo\n\n----- FILE:  -----\n",
        encoding="utf-8",
    )

    with pytest.raises(SnapshotParseError, match="Plain snapshots"):
        PlainSnapshotParser().parse(empty_snapshot)
    with pytest.raises(SnapshotParseError, match="Malformed plain file marker"):
        PlainSnapshotParser().parse(malformed_file_snapshot)
    with pytest.raises(SnapshotParseError, match="Empty path"):
        PlainSnapshotParser().parse(empty_marker_snapshot)


def test_plain_parser_rejects_metadata_without_blank_line_and_mismatched_end(tmp_path):
    missing_blank = tmp_path / "missing-blank.txt"
    missing_blank.write_text(
        """# Project snapshot: demo

----- FILE: a.txt -----
Size: 1 bytes | Mtime: 1.0 | SHA256: abcdef
content
----- END FILE: a.txt -----
""",
        encoding="utf-8",
    )
    mismatched_end = tmp_path / "mismatched.txt"
    mismatched_end.write_text(
        """# Project snapshot: demo

----- FILE: a.txt -----
content
----- END FILE: b.txt -----
""",
        encoding="utf-8",
    )

    with pytest.raises(SnapshotParseError, match="Expected blank line"):
        PlainSnapshotParser().parse(missing_blank)
    with pytest.raises(SnapshotParseError, match="Mismatched"):
        PlainSnapshotParser().parse(mismatched_end)


def test_plain_parser_rejects_metadata_at_eof_and_non_numeric_mtime(tmp_path):
    metadata_at_eof = tmp_path / "metadata-eof.txt"
    metadata_at_eof.write_text(
        """# Project snapshot: demo

----- FILE: a.txt -----
Size: 1 bytes | Mtime: 1.0 | SHA256: abcdef
""",
        encoding="utf-8",
    )
    bad_mtime = tmp_path / "bad-mtime.txt"
    bad_mtime.write_text(
        """# Project snapshot: demo

----- FILE: a.txt -----
Size: 1 bytes | Mtime: not-a-float | SHA256: abcdef

content
----- END FILE: a.txt -----
""",
        encoding="utf-8",
    )

    with pytest.raises(SnapshotParseError, match="Missing blank line"):
        PlainSnapshotParser().parse(metadata_at_eof)
    with pytest.raises(SnapshotParseError, match="Malformed plain metadata"):
        PlainSnapshotParser().parse(bad_mtime)


def test_plain_parser_project_name_fallback_branches():
    parser = PlainSnapshotParser()

    assert parser._parse_project_name([]) is None
    assert parser._parse_project_name(["not a project header\n"]) is None


def test_plain_parser_rejects_malformed_end_marker(tmp_path):
    snapshot = tmp_path / "snapshot.txt"
    snapshot.write_text(
        """# Project snapshot: demo

----- FILE: a.txt -----
content
----- END FILE broken -----
""",
        encoding="utf-8",
    )

    with pytest.raises(SnapshotParseError, match="Malformed plain file end marker"):
        PlainSnapshotParser().parse(snapshot)


def test_plain_parser_wraps_read_errors(monkeypatch, tmp_path):
    snapshot = tmp_path / "snapshot.txt"
    snapshot.write_text("# Project snapshot: demo\n", encoding="utf-8")

    def raise_read_error(*_args, **_kwargs):
        raise OSError("cannot read")

    monkeypatch.setattr(Path, "read_text", raise_read_error)

    with pytest.raises(SnapshotParseError, match="Could not read"):
        PlainSnapshotParser().parse(snapshot)


def test_json_parser_rejects_root_project_and_entry_shape_errors(tmp_path):
    parser = JsonSnapshotParser()
    root_list = tmp_path / "root-list.json"
    root_list.write_text("[]", encoding="utf-8")
    bad_project = tmp_path / "bad-project.json"
    bad_project.write_text(json.dumps({"project": 123, "entries": []}), encoding="utf-8")
    bad_entry = tmp_path / "bad-entry.json"
    bad_entry.write_text(json.dumps({"entries": ["not-object"]}), encoding="utf-8")
    missing_type = tmp_path / "missing-type.json"
    missing_type.write_text(json.dumps({"entries": [{"path": "a.txt"}]}), encoding="utf-8")

    with pytest.raises(SnapshotParseError, match="root"):
        parser.parse(root_list)
    with pytest.raises(SnapshotParseError, match="project"):
        parser.parse(bad_project)
    with pytest.raises(SnapshotParseError, match="entry 0"):
        parser.parse(bad_entry)
    with pytest.raises(SnapshotParseError, match="'type'"):
        parser.parse(missing_type)


def test_json_parser_rejects_entry_field_errors(tmp_path):
    parser = JsonSnapshotParser()
    cases = [
        ({"type": "file", "path": "a.txt"}, "'content'"),
        ({"type": "directory", "path": 1}, "'path'"),
        ({"type": "skipped", "path": "a.txt"}, "'reason'"),
        ({"type": "error", "path": "a.txt"}, "message"),
        (
            {"type": "file", "path": "a.txt", "content": "", "metadata": []},
            "metadata",
        ),
        (
            {"type": "file", "path": "a.txt", "content": "", "metadata": {"size": True}},
            "metadata.size",
        ),
        (
            {"type": "file", "path": "a.txt", "content": "", "metadata": {"mtime": "bad"}},
            "metadata.mtime",
        ),
    ]

    for index, (entry, message) in enumerate(cases):
        snapshot = tmp_path / f"case-{index}.json"
        snapshot.write_text(json.dumps({"entries": [entry]}), encoding="utf-8")
        with pytest.raises(SnapshotParseError, match=message):
            parser.parse(snapshot)


def test_json_parser_rejects_schema_version_errors(tmp_path):
    parser = JsonSnapshotParser()
    non_integer = tmp_path / "non-integer.json"
    non_integer.write_text(json.dumps({"schema_version": "bad", "entries": []}), encoding="utf-8")
    too_new = tmp_path / "too-new.json"
    too_new.write_text(json.dumps({"schema_version": 999, "entries": []}), encoding="utf-8")

    with pytest.raises(SnapshotParseError, match="schema_version"):
        parser.parse(non_integer)
    with pytest.raises(SnapshotParseError, match="newer"):
        parser.parse(too_new)


def test_json_parser_wraps_read_errors(monkeypatch, tmp_path):
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text("{}", encoding="utf-8")

    def raise_open_error(*_args, **_kwargs):
        raise OSError("cannot open")

    monkeypatch.setattr(Path, "open", raise_open_error)

    with pytest.raises(SnapshotParseError, match="Could not read"):
        JsonSnapshotParser().parse(snapshot)


def test_xml_parser_rejects_root_children_and_metadata_errors(tmp_path):
    parser = XmlSnapshotParser()
    wrong_root = tmp_path / "wrong-root.xml"
    wrong_root.write_text("<snapshot />", encoding="utf-8")
    file_with_child = tmp_path / "file-child.xml"
    file_with_child.write_text(
        '<project><file path="a.txt"><child /></file></project>',
        encoding="utf-8",
    )
    error_with_child = tmp_path / "error-child.xml"
    error_with_child.write_text(
        '<project><error path="a.txt"><child /></error></project>',
        encoding="utf-8",
    )
    bad_size = tmp_path / "bad-size.xml"
    bad_size.write_text('<project><file path="a.txt" size="bad" /></project>', encoding="utf-8")
    bad_mtime = tmp_path / "bad-mtime.xml"
    bad_mtime.write_text('<project><file path="a.txt" mtime="bad" /></project>', encoding="utf-8")

    with pytest.raises(SnapshotParseError, match="root"):
        parser.parse(wrong_root)
    with pytest.raises(SnapshotParseError, match="child elements"):
        parser.parse(file_with_child)
    with pytest.raises(SnapshotParseError, match="child elements"):
        parser.parse(error_with_child)
    with pytest.raises(SnapshotParseError, match="size"):
        parser.parse(bad_size)
    with pytest.raises(SnapshotParseError, match="mtime"):
        parser.parse(bad_mtime)


def test_xml_parser_parses_error_entry(tmp_path):
    snapshot = tmp_path / "snapshot.xml"
    snapshot.write_text(
        '<project><error path="broken.txt">failed</error></project>',
        encoding="utf-8",
    )

    document = XmlSnapshotParser().parse(snapshot)

    assert document.entries[0].message == "failed"


def test_xml_parser_rejects_schema_and_hash_errors(tmp_path):
    parser = XmlSnapshotParser()
    bad_schema = tmp_path / "bad-schema.xml"
    bad_schema.write_text('<project schema_version="bad" />', encoding="utf-8")
    too_new = tmp_path / "too-new.xml"
    too_new.write_text('<project schema_version="999" />', encoding="utf-8")
    bad_hash = tmp_path / "bad-hash.xml"
    bad_hash.write_text('<project><file path="a.txt" sha256="bad" /></project>', encoding="utf-8")

    with pytest.raises(SnapshotParseError, match="schema_version"):
        parser.parse(bad_schema)
    with pytest.raises(SnapshotParseError, match="newer"):
        parser.parse(too_new)
    with pytest.raises(SnapshotParseError, match="sha256"):
        parser.parse(bad_hash)


def test_xml_parser_wraps_read_errors(monkeypatch, tmp_path):
    snapshot = tmp_path / "snapshot.xml"
    snapshot.write_text("<project />", encoding="utf-8")

    def raise_parse_error(*_args, **_kwargs):
        raise OSError("cannot parse")

    monkeypatch.setattr("xml.etree.ElementTree.parse", raise_parse_error)

    with pytest.raises(SnapshotParseError, match="Could not read"):
        XmlSnapshotParser().parse(snapshot)


def test_restore_rejects_unsupported_explicit_format(tmp_path):
    snapshot = tmp_path / "snapshot.md"
    snapshot.write_text("# Project: `demo`\n", encoding="utf-8")

    with pytest.raises(SnapshotParseError, match="not supported"):
        restore_project(snapshot, tmp_path / "restored", RestoreOptions(format_name="markdown"))


def test_restore_rejects_missing_snapshot_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        restore_project(tmp_path / "missing.json", tmp_path / "restored")


def test_restore_counts_error_entries(tmp_path):
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps(
            {
                "entries": [
                    {"type": "error", "path": "broken.txt", "message": "failed"},
                ]
            }
        ),
        encoding="utf-8",
    )

    result = restore_project(snapshot, tmp_path / "restored", RestoreOptions(format_name="json"))

    assert result.error_entries == 1


def test_restore_ignores_unknown_runtime_entry_type(monkeypatch, tmp_path):
    class UnknownEntry:
        path = PurePosixPath("ignored.txt")

    class FakeParser:
        def parse(self, _snapshot_file):
            return SnapshotDocument(
                project_name="demo",
                format_name="fake",
                entries=(UnknownEntry(),),
            )

    snapshot = tmp_path / "snapshot.fake"
    snapshot.write_text("fake\n", encoding="utf-8")
    monkeypatch.setitem(restorer_module.PARSERS, "fake", FakeParser)

    result = restore_project(snapshot, tmp_path / "restored", RestoreOptions(format_name="fake"))

    assert result.files_written == 0
    assert result.directories_created == 0
    assert result.skipped_entries == 0
    assert result.error_entries == 0


def test_restore_rejects_empty_and_nul_paths(tmp_path):
    empty_path_snapshot = tmp_path / "empty.json"
    empty_path_snapshot.write_text(
        json.dumps({"entries": [{"type": "file", "path": "", "content": ""}]}),
        encoding="utf-8",
    )
    nul_path_snapshot = tmp_path / "nul.json"
    nul_path_snapshot.write_text(
        json.dumps({"entries": [{"type": "file", "path": "bad\u0000path", "content": ""}]}),
        encoding="utf-8",
    )

    with pytest.raises(SecurityError, match="Empty"):
        restore_project(empty_path_snapshot, tmp_path / "restored-empty")
    with pytest.raises(SecurityError, match="Unsafe"):
        restore_project(nul_path_snapshot, tmp_path / "restored-nul")


def test_restore_rejects_resolved_path_outside_output(monkeypatch, tmp_path):
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps({"entries": [{"type": "file", "path": "safe.txt", "content": ""}]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(restorer_module, "is_safe_path", lambda _base, _target: False)

    with pytest.raises(SecurityError, match="Path traversal"):
        restore_project(snapshot, tmp_path / "restored")


def test_is_safe_path_returns_false_when_resolve_fails(monkeypatch, tmp_path):
    def raise_resolve_error(self):
        raise OSError("cannot resolve")

    monkeypatch.setattr(Path, "resolve", raise_resolve_error)

    assert is_safe_path(tmp_path, tmp_path / "file.txt") is False
