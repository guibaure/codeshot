from pathlib import Path
from typing import Optional
import pathspec

DEFAULT_IGNORES = {
    ".git/",
    "node_modules/",
    "__pycache__/",
    ".venv/",
    "venv/",
    "dist/",
    "build/",
}

class IgnoreFilter:
    def __init__(self, root_dir: Path, additional_ignores: Optional[list[str]] = None) -> None:
        self.root_dir = root_dir
        
        # Load lines from .gitignore if it exists
        gitignore_path = root_dir / ".gitignore"
        lines = []
        if gitignore_path.is_file():
            try:
                lines = gitignore_path.read_text(encoding="utf-8").splitlines()
            except OSError:
                pass
                
        # Append default ignores and any additional CLI ignores
        lines.extend(DEFAULT_IGNORES)
        if additional_ignores:
            lines.extend(additional_ignores)
            
        self.spec = pathspec.PathSpec.from_lines('gitignore', lines)

    def should_ignore(self, path: Path) -> bool:
        """
        Return True if the path matches the gitignore specification.
        """
        # Pathspec expects POSIX-style paths relative to the root
        try:
            rel_path = path.relative_to(self.root_dir)
        except ValueError:
            return False  # Not relative to root, shouldn't happen during normal traversal
            
        # Optimization: Don't evaluate the root itself
        if rel_path == Path('.'):
            return False

        str_path = rel_path.as_posix()
        if path.is_dir():
            str_path += '/'
            
        return self.spec.match_file(str_path)


def is_probably_text_file(path: Path) -> bool:
    """
    Try to determine whether a file is text-readable.
    This is a simple approach suitable for a first version.
    """
    try:
        # Check if file exists and is not empty before reading
        if not path.exists() or path.stat().st_size == 0:
            return True
            
        with path.open("r", encoding="utf-8") as file:
            file.read(2048)
        return True
    except (UnicodeDecodeError, OSError):
        return False
