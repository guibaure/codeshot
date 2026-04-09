# CodeShot

CodeShot is a simple directory-to-text flattener designed to create codebase snapshots. It recursively traverses a directory and bundles the project structure and file contents into a single readable text file, making it ideal for sharing context with language models or for human review.

## Features

- **Recursive Traversal:** Capture the entire project structure.
- **Ignore Rules:** Automatically skip common directories like `.git`, `node_modules`, and `.venv`.
- **Text Detection:** Safely skip binary files.
- **Size Limits:** Avoid including excessively large files.
- **Modular Design:** Easy to extend with new formats or filters.

## Installation

Ensure you have Python 3.14 or later installed. It is recommended to use `uv` for management.

```bash
# Clone the repository
git clone https://github.com/guibaure/codeshot.git
cd codeshot

# Install dependencies and the package
uv sync
```

## Usage

Run CodeShot from the command line:

```bash
codeshot path/to/your/project --output snapshot.txt
```

### Options

- `path/to/your/project`: The directory you want to flatten.
- `--output`, `-o`: The path to the output file (default: `project_snapshot.txt`).
- `--ignore`: Additional directory or file names to ignore.
- `--max-file-size`: Skip files larger than this size in bytes (default: 1,000,000).

## Example Output

```text
# Project snapshot: my_project

===== DIRECTORY: src =====

----- FILE: src/main.py -----
def main():
    print("Hello, World!")
----- END FILE: src/main.py -----

----- FILE: README.md -----
# My Project
----- END FILE: README.md -----
```

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
