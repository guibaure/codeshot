import pytest
from pathlib import Path
from codeshot.restorer import restore_project, is_safe_path, SecurityError

def test_is_safe_path(tmp_path):
    base = tmp_path / "base"
    base.mkdir()
    
    # Safe paths
    assert is_safe_path(base, base / "file.txt") is True
    assert is_safe_path(base, base / "dir" / "file.txt") is True
    
    # Unsafe paths
    assert is_safe_path(base, base.parent / "other.txt") is False
    assert is_safe_path(base, base / ".." / "other.txt") is False
    assert is_safe_path(base, Path("/etc/passwd")) is False

def test_restore_project(tmp_path):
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
    restore_project(snapshot_file, output_dir)
    
    assert (output_dir / "src" / "main.py").exists()
    assert (output_dir / "src" / "main.py").read_text(encoding="utf-8") == "def main():\n    pass\n"
    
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
    
    with pytest.raises(SecurityError, match="Path traversal detected"):
        restore_project(snapshot_file, output_dir)
