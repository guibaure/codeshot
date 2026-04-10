# Project: `codeshot`

### File: `__init__.py`

```python

```

### File: `cli.py`

```python
import argparse
from pathlib import Path
from codeshot.flattener import flatten_project
from codeshot.filters import DEFAULT_IGNORES
from codeshot.formats import FORMATTERS

def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Flatten a project directory into a single text file."
    )

    parser.add_argument(
        "input_directory",
        type=Path,
        help="The project directory to flatten.",
    )

    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=Path("project_snapshot.txt"),
        help="The output file path.",
    )

    parser.add_argument(
        "--format",
        "-f",
        choices=list(FORMATTERS.keys()),
        default="plain",
        help="The output format (plain, markdown, json).",
    )

    parser.add_argument(
        "--ignore",
        nargs="*",
        default=list(DEFAULT_IGNORES),
        help="File or directory names to ignore.",
    )

    parser.add_argument(
        "--max-file-size",
        type=int,
        default=1_000_000,
        help="Maximum file size in bytes. Larger files will be skipped.",
    )

    return parser.parse_args()

def main() -> None:
    args = parse_arguments()

    formatter_class = FORMATTERS[args.format]
    formatter = formatter_class()

    try:
        flatten_project(
            input_dir=args.input_directory,
            output_file=args.output,
            ignored_names=set(args.ignore),
            formatter=formatter,
            max_file_size=args.max_file_size,
        )
        print(f"Successfully flattened {args.input_directory} to {args.output}")
    except Exception as e:
        print(f"Error: {e}")
        exit(1)

if __name__ == "__main__":
    main()
```

### File: `filters.py`

```python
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
```

### File: `flattener.py`

```python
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
```

### File: `formats.py`

````python
import json
from pathlib import Path
from typing import Protocol, IO

class Formatter(Protocol):
    def start_project(self, out: IO[str], project_name: str) -> None: ...
    def end_project(self, out: IO[str]) -> None: ...
    def format_directory(self, out: IO[str], relative_path: Path) -> None: ...
    def format_file(self, out: IO[str], relative_path: Path, content: str) -> None: ...
    def format_skipped(self, out: IO[str], relative_path: Path, reason: str) -> None: ...
    def format_error(self, out: IO[str], relative_path: Path, error_msg: str) -> None: ...

class PlainFormatter:
    def start_project(self, out: IO[str], project_name: str) -> None:
        out.write(f"# Project snapshot: {project_name}\n\n")

    def end_project(self, out: IO[str]) -> None:
        pass

    def format_directory(self, out: IO[str], relative_path: Path) -> None:
        out.write(f"===== DIRECTORY: {relative_path} =====\n\n")

    def format_file(self, out: IO[str], relative_path: Path, content: str) -> None:
        out.write(f"----- FILE: {relative_path} -----\n")
        out.write(content)
        if not content.endswith("\n"):
            out.write("\n")
        out.write(f"----- END FILE: {relative_path} -----\n\n")

    def format_skipped(self, out: IO[str], relative_path: Path, reason: str) -> None:
        out.write(f"----- SKIPPED {reason.upper()} FILE: {relative_path} -----\n\n")

    def format_error(self, out: IO[str], relative_path: Path, error_msg: str) -> None:
        out.write(f"----- FILE: {relative_path} -----\n")
        out.write(f"[{error_msg}]\n")
        out.write(f"----- END FILE: {relative_path} -----\n\n")

class MarkdownFormatter:
    def _get_fence(self, content: str) -> str:
        fence = "```"
        while fence in content:
            fence += "`"
        return fence

    def _get_lang(self, path: Path) -> str:
        ext = path.suffix.lower().strip('.')
        mapping = {
            'py': 'python', 'js': 'javascript', 'ts': 'typescript',
            'md': 'markdown', 'json': 'json', 'html': 'html', 'css': 'css'
        }
        return mapping.get(ext, ext)

    def start_project(self, out: IO[str], project_name: str) -> None:
        out.write(f"# Project: `{project_name}`\n\n")

    def end_project(self, out: IO[str]) -> None:
        pass

    def format_directory(self, out: IO[str], relative_path: Path) -> None:
        out.write(f"## Directory: `{relative_path}`\n\n")

    def format_file(self, out: IO[str], relative_path: Path, content: str) -> None:
        out.write(f"### File: `{relative_path}`\n\n")
        fence = self._get_fence(content)
        lang = self._get_lang(relative_path)
        out.write(f"{fence}{lang}\n")
        out.write(content)
        if not content.endswith("\n"):
            out.write("\n")
        out.write(f"{fence}\n\n")

    def format_skipped(self, out: IO[str], relative_path: Path, reason: str) -> None:
        out.write(f"### File: `{relative_path}`\n\n")
        out.write(f"> **Skipped:** {reason}\n\n")

    def format_error(self, out: IO[str], relative_path: Path, error_msg: str) -> None:
        out.write(f"### File: `{relative_path}`\n\n")
        out.write(f"> **Error:** {error_msg}\n\n")

class JsonFormatter:
    def __init__(self) -> None:
        self.first_entry = True

    def _write_comma(self, out: IO[str]) -> None:
        if self.first_entry:
            self.first_entry = False
        else:
            out.write(",\n")

    def start_project(self, out: IO[str], project_name: str) -> None:
        out.write("{\n")
        out.write(f'  "project": {json.dumps(project_name)},\n')
        out.write('  "entries": [\n')

    def end_project(self, out: IO[str]) -> None:
        out.write("\n  ]\n}\n")

    def format_directory(self, out: IO[str], relative_path: Path) -> None:
        self._write_comma(out)
        entry = {"type": "directory", "path": str(relative_path)}
        out.write("    " + json.dumps(entry))

    def format_file(self, out: IO[str], relative_path: Path, content: str) -> None:
        self._write_comma(out)
        entry = {"type": "file", "path": str(relative_path), "content": content}
        out.write("    " + json.dumps(entry))

    def format_skipped(self, out: IO[str], relative_path: Path, reason: str) -> None:
        self._write_comma(out)
        entry = {"type": "skipped", "path": str(relative_path), "reason": reason}
        out.write("    " + json.dumps(entry))

    def format_error(self, out: IO[str], relative_path: Path, error_msg: str) -> None:
        self._write_comma(out)
        entry = {"type": "error", "path": str(relative_path), "error": error_msg}
        out.write("    " + json.dumps(entry))

FORMATTERS = {
    "plain": PlainFormatter,
    "markdown": MarkdownFormatter,
    "json": JsonFormatter,
}
````

