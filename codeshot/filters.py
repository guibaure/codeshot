from pathlib import Path

DEFAULT_IGNORES = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
}


def should_ignore(path: Path, ignored_names: set[str]) -> bool:
    """
    Return True if any part of the path should be ignored.
    """
    return any(part in ignored_names for part in path.parts)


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
