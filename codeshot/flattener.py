from pathlib import Path
from typing import Optional
from codeshot.filters import should_ignore, is_probably_text_file
from codeshot.formats import Formatter

def flatten_project(
    input_dir: Path,
    output_file: Path,
    ignored_names: set[str],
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

            relative_path = path.relative_to(input_dir)

            if should_ignore(relative_path, ignored_names):
                continue

            if path.is_dir():
                formatter.format_directory(out, relative_path)
                continue

            if not path.is_file():
                continue

            if max_file_size is not None and path.stat().st_size > max_file_size:
                formatter.format_skipped(out, relative_path, "large")
                continue

            if not is_probably_text_file(path):
                formatter.format_skipped(out, relative_path, "binary")
                continue

            try:
                content = path.read_text(encoding="utf-8")
                formatter.format_file(out, relative_path, content)
            except UnicodeDecodeError:
                formatter.format_error(out, relative_path, "Could not decode file as UTF-8")
            except OSError as error:
                formatter.format_error(out, relative_path, f"Could not read file: {error}")

        formatter.end_project(out)
