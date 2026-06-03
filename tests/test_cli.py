import hashlib
import json

import pytest

from codeshot.cli import main, parse_arguments


def test_parse_arguments_keeps_flatten_shorthand():
    args = parse_arguments(["path/to/project", "--output", "snapshot.txt"])

    assert args.command == "flatten"
    assert str(args.input_directory) == "path/to/project"
    assert str(args.output) == "snapshot.txt"


def test_parse_arguments_accepts_restore_format():
    args = parse_arguments(
        ["restore", "snapshot.json", "--output-dir", "restored", "--format", "json"]
    )

    assert args.command == "restore"
    assert args.format == "json"


def test_cli_flatten_shorthand_writes_snapshot(tmp_path, capsys):
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    (project_dir / "README.md").write_text("# Demo\n", encoding="utf-8")
    snapshot_file = tmp_path / "snapshot.txt"

    main([str(project_dir), "--output", str(snapshot_file)])

    captured = capsys.readouterr()
    assert "Successfully flattened" in captured.out
    assert "----- FILE: README.md -----" in snapshot_file.read_text(encoding="utf-8")


def test_cli_restore_json_explicit_format(tmp_path, capsys):
    content = "hello\n"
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
                        "metadata": {
                            "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest()
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    output_dir = tmp_path / "restored"

    main(["restore", str(snapshot_file), "--output-dir", str(output_dir), "--format", "json"])

    captured = capsys.readouterr()
    assert "1 files written" in captured.out
    assert (output_dir / "README.md").read_text(encoding="utf-8") == content


def test_cli_restore_xml_explicit_format(tmp_path, capsys):
    content = "hello & goodbye\n"
    sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
    snapshot_file = tmp_path / "snapshot.xml"
    snapshot_file.write_text(
        f"""<?xml version="1.0" encoding="UTF-8"?>
<project schema_version="1">
  <file path="README.md" sha256="{sha256}">hello &amp; goodbye
</file>
</project>
""",
        encoding="utf-8",
    )
    output_dir = tmp_path / "restored"

    main(["restore", str(snapshot_file), "--output-dir", str(output_dir), "--format", "xml"])

    captured = capsys.readouterr()
    assert "1 files written" in captured.out
    assert (output_dir / "README.md").read_text(encoding="utf-8") == content


def test_cli_restore_markdown_fails_truthfully(tmp_path, capsys):
    snapshot_file = tmp_path / "snapshot.md"
    snapshot_file.write_text("# Project: `demo`\n", encoding="utf-8")

    with pytest.raises(SystemExit) as excinfo:
        main(["restore", str(snapshot_file), "--output-dir", str(tmp_path / "restored")])

    captured = capsys.readouterr()
    assert excinfo.value.code == 1
    assert "Markdown snapshots are generation-only" in captured.err
