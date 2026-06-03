from pathlib import Path

import pytest

from codeshot.filters import IgnoreFilter
from codeshot.flattener import flatten_project
from codeshot.formats import JsonFormatter, PlainFormatter, XmlFormatter
from codeshot.restorer import RestoreOptions, restore_project


def create_sample_project(project_dir: Path) -> dict[str, str]:
    files = {
        "README.md": "# Hello\n",
        "src/main.py": "print('hello')\n",
        "src/data.txt": "alpha\nbeta\n",
        "special/chars.txt": "a < b & c > d\ncontains ]]> safely\n",
    }
    for relative_path, content in files.items():
        path = project_dir / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return files


def assert_restored_files(restored_dir: Path, expected: dict[str, str]) -> None:
    for relative_path, content in expected.items():
        assert (restored_dir / relative_path).read_text(encoding="utf-8") == content


@pytest.mark.parametrize(
    ("formatter", "format_name", "suffix"),
    [
        (PlainFormatter(), "plain", ".txt"),
        (JsonFormatter(), "json", ".json"),
        (XmlFormatter(), "xml", ".xml"),
    ],
)
def test_flatten_restore_roundtrip_for_restorable_formats(
    tmp_path,
    formatter,
    format_name,
    suffix,
):
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    expected_files = create_sample_project(project_dir)
    (project_dir / "binary.bin").write_bytes(b"\xff\xfe\x00")
    (project_dir / "large.txt").write_text("x" * 100, encoding="utf-8")

    snapshot_file = tmp_path / f"snapshot{suffix}"
    restored_dir = tmp_path / f"restored-{format_name}"

    flatten_project(
        input_dir=project_dir,
        output_file=snapshot_file,
        ignore_filter=IgnoreFilter(project_dir, []),
        formatter=formatter,
        max_file_size=64,
    )
    result = restore_project(
        snapshot_file,
        restored_dir,
        RestoreOptions(format_name=format_name),
    )

    assert result.files_written == len(expected_files)
    assert result.skipped_entries == 2
    assert_restored_files(restored_dir, expected_files)
    assert not (restored_dir / "binary.bin").exists()
    assert not (restored_dir / "large.txt").exists()


def test_restore_auto_detects_json_snapshot(tmp_path):
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    expected_files = create_sample_project(project_dir)
    snapshot_file = tmp_path / "snapshot.json"
    restored_dir = tmp_path / "restored"

    flatten_project(
        input_dir=project_dir,
        output_file=snapshot_file,
        ignore_filter=IgnoreFilter(project_dir, []),
        formatter=JsonFormatter(),
    )
    restore_project(snapshot_file, restored_dir)

    assert_restored_files(restored_dir, expected_files)
