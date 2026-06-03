# CodeShot

CodeShot is a Python CLI for creating readable, shareable snapshots of a
project's current filesystem state. It recursively traverses a directory,
filters irrelevant files, and writes the selected project structure and UTF-8
text contents into one snapshot file.

CodeShot is intended for language-model review, human inspection, and safe
restoration from restorable snapshot formats. It does not export Git history,
commits, branches, tags, deleted files, or previous file versions.

## Features

- Recursive project traversal.
- `.gitignore`, default ignore, and additional CLI ignore support.
- Binary-file and file-size skipping.
- File metadata capture: size, modification time, and SHA-256.
- Output formats: plain text, Markdown, JSON, and XML.
- Restore support for plain, JSON, and XML snapshots.
- Path traversal protection before restored files are written.
- SHA-256 verification during restore when metadata is available.

## Installation

CodeShot currently requires Python 3.14 or later. The repository uses `uv` for
environment and dependency management.

```bash
git clone https://github.com/guibaure/codeshot.git
cd codeshot
uv sync
```

## Usage

### Flatten

```bash
codeshot flatten path/to/project --output snapshot.txt --format plain
codeshot flatten path/to/project --output snapshot.md --format markdown
codeshot flatten path/to/project --output snapshot.json --format json
codeshot flatten path/to/project --output snapshot.xml --format xml
```

The legacy shorthand still works and is treated as `flatten`:

```bash
codeshot path/to/project --output snapshot.txt
```

Flatten options:

- `input_directory`: directory to snapshot.
- `--output`, `-o`: output file path. Defaults to `project_snapshot.txt`.
- `--format`, `-f`: output format: `plain`, `markdown`, `json`, or `xml`.
- `--ignore`: additional file or directory patterns to ignore.
- `--max-file-size`: skip files larger than this size in bytes. Defaults to
  `1,000,000`.

### Restore

```bash
codeshot restore snapshot.txt --output-dir restored --format plain
codeshot restore snapshot.json --output-dir restored --format json
codeshot restore snapshot.xml --output-dir restored --format xml
codeshot restore snapshot.json --output-dir restored --format auto
```

Restore options:

- `snapshot_file`: snapshot file to restore.
- `--output-dir`, `-o`: destination directory for restored files.
- `--format`, `-f`: restore format: `auto`, `plain`, `json`, or `xml`.

`auto` detects plain, JSON, and XML snapshots. Markdown snapshots are
generation-only and intentionally not restorable in the current design.

## Format Matrix

| Format | Generate | Restore | Recommended use |
| --- | ---: | ---: | --- |
| plain | Yes | Yes | Human-readable legacy snapshots |
| markdown | Yes | No | Human-readable or LLM display |
| json | Yes | Yes | Recommended round-trip format |
| xml | Yes | Yes | Structured LLM-friendly snapshots |

JSON is the preferred format for machine round-trip workflows because it has a
stable structured representation and avoids delimiter parsing.

## Restore Safety

Before writing restored files, CodeShot validates every snapshot path and
rejects:

- absolute paths;
- empty paths;
- `..` traversal;
- paths that resolve outside the output directory.

When SHA-256 metadata is present, CodeShot verifies restored file content before
writing. Malformed snapshots and fatal security or integrity failures are
reported explicitly.

## Example Plain Output

```text
# Project snapshot: my_project

===== DIRECTORY: src =====

----- FILE: src/main.py -----
Size: 39 bytes | Mtime: 12345.6 | SHA256: ...

def main():
    print("Hello, World!")
----- END FILE: src/main.py -----
```

## Validation

Run the test suite with:

```bash
uv run pytest
```

Run the configured line and branch coverage gate with:

```bash
uv run coverage run -m pytest
uv run coverage report
```

The current coverage threshold is 100% for the `codeshot` package.

## Licence

This project is licensed under the MIT Licence. See [LICENSE](LICENSE) for
details.
