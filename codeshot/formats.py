from pathlib import Path

def format_directory_header(relative_path: Path) -> str:
    """
    Format the header for a directory.
    """
    return f"===== DIRECTORY: {relative_path} =====\n\n"

def format_file_start(relative_path: Path) -> str:
    """
    Format the start marker for a file.
    """
    return f"----- FILE: {relative_path} -----\n"

def format_file_end(relative_path: Path) -> str:
    """
    Format the end marker for a file.
    """
    return f"----- END FILE: {relative_path} -----\n\n"

def format_skipped_large_file(relative_path: Path) -> str:
    """
    Format the marker for a skipped large file.
    """
    return f"----- SKIPPED LARGE FILE: {relative_path} -----\n\n"

def format_skipped_binary_file(relative_path: Path) -> str:
    """
    Format the marker for a skipped binary file.
    """
    return f"----- SKIPPED BINARY FILE: {relative_path} -----\n\n"

def format_decode_error(relative_path: Path) -> str:
    """
    Format the error message for a decode error.
    """
    return "[Could not decode file as UTF-8]\n"

def format_read_error(relative_path: Path, error: Exception) -> str:
    """
    Format the error message for a read error.
    """
    return f"[Could not read file: {error}]\n"
