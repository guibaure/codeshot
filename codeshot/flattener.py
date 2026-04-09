from pathlib import Path
from typing import Optional
from codeshot.filters import should_ignore, is_probably_text_file
from codeshot import formats

def flatten_project(
    input_dir: Path,
    output_file: Path,
    ignored_names: set[str],
    max_file_size: Optional[int] = None,
) -> None:
    """
    Flatten a project directory into a single text file.
    """
    input_dir = input_dir.resolve()
    output_file = output_file.resolve()

    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory does not exist: {input_dir}")

    if not input_dir.is_dir():
        raise NotADirectoryError(f"Input path is not a directory: {input_dir}")

    with output_file.open("w", encoding="utf-8") as out:
        out.write(f"# Project snapshot: {input_dir.name}\n\n")

        for path in sorted(input_dir.rglob("*")):
            # Skip the output file if it's inside the input directory
            if path.resolve() == output_file:
                continue

            relative_path = path.relative_to(input_dir)

            if should_ignore(relative_path, ignored_names):
                continue

            if path.is_dir():
                out.write(formats.format_directory_header(relative_path))
                continue

            if not path.is_file():
                continue

            if max_file_size is not None and path.stat().st_size > max_file_size:
                out.write(formats.format_skipped_large_file(relative_path))
                continue

            if not is_probably_text_file(path):
                out.write(formats.format_skipped_binary_file(relative_path))
                continue

            out.write(formats.format_file_start(relative_path))

            try:
                content = path.read_text(encoding="utf-8")
                out.write(content)
                if not content.endswith("\n"):
                    out.write("\n")
            except UnicodeDecodeError:
                out.write(formats.format_decode_error(relative_path))
            except OSError as error:
                out.write(formats.format_read_error(relative_path, error))

            out.write(formats.format_file_end(relative_path))
