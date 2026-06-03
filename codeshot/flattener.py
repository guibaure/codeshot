from pathlib import Path
from typing import Optional
import hashlib
from codeshot.filters import IgnoreFilter, is_probably_text_file
from codeshot.formats import Formatter
from codeshot.snapshot import FileMetadata

def flatten_project(
    input_dir: Path,
    output_file: Path,
    ignore_filter: IgnoreFilter,
    formatter: Formatter,
    max_file_size: Optional[int] = None,
) -> None:
    """
    Flatten a project directory into a single file using the given formatter.
    """
    input_dir = input_dir.resolve()
    output_file = output_file.resolve()

    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")

    if not input_dir.is_dir():
        raise NotADirectoryError(f"Input path is not a directory: {input_dir}")

    with output_file.open("w", encoding="utf-8") as out:
        formatter.start_project(out, input_dir.name)

        for path in sorted(input_dir.rglob("*")):
            # Skip the output file if it's inside the input directory
            if path.resolve() == output_file:
                continue

            if ignore_filter.should_ignore(path):
                continue

            relative_path = path.relative_to(input_dir)

            if path.is_dir():
                formatter.format_directory(out, relative_path)
                continue

            if not path.is_file():
                continue

            file_stat = path.stat()

            if max_file_size is not None and file_stat.st_size > max_file_size:
                formatter.format_skipped(out, relative_path, "large")
                continue

            if not is_probably_text_file(path):
                formatter.format_skipped(out, relative_path, "binary")
                continue

            try:
                content = path.read_text(encoding="utf-8")
                sha256_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
                metadata = FileMetadata(
                    size=file_stat.st_size,
                    mtime=file_stat.st_mtime,
                    sha256=sha256_hash,
                )
                formatter.format_file(out, relative_path, content, metadata)
            except UnicodeDecodeError:
                formatter.format_error(out, relative_path, "Could not decode file as UTF-8")
            except OSError as error:
                formatter.format_error(out, relative_path, f"Could not read file: {error}")

        formatter.end_project(out)
