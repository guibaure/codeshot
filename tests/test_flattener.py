import pytest
from pathlib import Path
from codeshot.flattener import flatten_project
from codeshot.formats import PlainFormatter, XmlFormatter
from codeshot.filters import IgnoreFilter

def test_flatten_project(tmp_path):
    # Setup: Create a dummy project structure
    project_dir = tmp_path / "test_project"
    project_dir.mkdir()
    
    module1 = project_dir / "module1"
    module1.mkdir()
    (module1 / "file1.txt").write_text("content1", encoding="utf-8")
    
    (project_dir / "file2.txt").write_text("content2", encoding="utf-8")
    
    output_file = tmp_path / "output.txt"
    
    ignore_filter = IgnoreFilter(project_dir, [])

    # Execution
    flatten_project(
        input_dir=project_dir,
        output_file=output_file,
        ignore_filter=ignore_filter,
        formatter=PlainFormatter(),
    )
    
    # Validation
    content = output_file.read_text(encoding="utf-8")
    
    assert "# Project snapshot: test_project" in content
    assert "===== DIRECTORY: module1 =====" in content
    assert "----- FILE: module1/file1.txt -----" in content
    assert "content1" in content
    assert "----- END FILE: module1/file1.txt -----" in content
    assert "----- FILE: file2.txt -----" in content
    assert "content2" in content
    assert "----- END FILE: file2.txt -----" in content

def test_flatten_project_ignore(tmp_path):
    # Setup
    project_dir = tmp_path / "test_project"
    project_dir.mkdir()
    (project_dir / "ignore_me").mkdir()
    (project_dir / "ignore_me" / "secret.txt").write_text("secret", encoding="utf-8")
    (project_dir / "keep_me.txt").write_text("keep", encoding="utf-8")
    
    (project_dir / ".gitignore").write_text("ignore_me/\n", encoding="utf-8")

    output_file = tmp_path / "output.txt"
    
    ignore_filter = IgnoreFilter(project_dir, [])

    # Execution
    flatten_project(
        input_dir=project_dir,
        output_file=output_file,
        ignore_filter=ignore_filter,
        formatter=PlainFormatter(),
    )
    
    # Validation
    content = output_file.read_text(encoding="utf-8")
    assert "secret.txt" not in content
    assert "keep_me.txt" in content


def test_flatten_project_skips_large_files(tmp_path):
    project_dir = tmp_path / "test_project"
    project_dir.mkdir()
    (project_dir / "large.txt").write_text("x" * 20, encoding="utf-8")

    output_file = tmp_path / "output.txt"

    flatten_project(
        input_dir=project_dir,
        output_file=output_file,
        ignore_filter=IgnoreFilter(project_dir, []),
        formatter=PlainFormatter(),
        max_file_size=10,
    )

    content = output_file.read_text(encoding="utf-8")
    assert "----- SKIPPED LARGE FILE: large.txt -----" in content
    assert "x" * 20 not in content


def test_flatten_project_skips_binary_files(tmp_path):
    project_dir = tmp_path / "test_project"
    project_dir.mkdir()
    (project_dir / "binary.bin").write_bytes(b"\xff\xfe\x00")

    output_file = tmp_path / "output.txt"

    flatten_project(
        input_dir=project_dir,
        output_file=output_file,
        ignore_filter=IgnoreFilter(project_dir, []),
        formatter=PlainFormatter(),
    )

    content = output_file.read_text(encoding="utf-8")
    assert "----- SKIPPED BINARY FILE: binary.bin -----" in content


def test_flatten_project_skips_output_file_inside_input_directory(tmp_path):
    project_dir = tmp_path / "test_project"
    project_dir.mkdir()
    (project_dir / "README.md").write_text("# Demo\n", encoding="utf-8")
    output_file = project_dir / "snapshot.txt"

    flatten_project(
        input_dir=project_dir,
        output_file=output_file,
        ignore_filter=IgnoreFilter(project_dir, []),
        formatter=PlainFormatter(),
    )

    content = output_file.read_text(encoding="utf-8")
    assert "----- FILE: README.md -----" in content
    assert "snapshot.txt" not in content
