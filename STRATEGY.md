# CodeShot Strategy Memo

## 1. Original Intent
CodeShot was conceived as a utility to "flatten" codebase structures into a single text file, specifically tailored to provide context to Large Language Models (LLMs) or for human code review. The primary goal is to extract directories, files, contents, and skip irrelevant (binary/large/ignored) files.

## 2. Evolution & Development Journey
The project was structured in a modular fashion from the start (April 9, 2026), evolving rapidly over a few days:
1. **Initial Foundation (0.1.0):** Basic `cli`, `flattener`, `filters` (ignore logic), and `formats`. Tests established.
2. **Pluggable Formats:** Introduction of `Formatter` protocol with `PlainFormatter`, `MarkdownFormatter`, and `JsonFormatter`.
3. **Gitignore Support:** Integrated `pathspec` to gracefully respect `.gitignore` logic.
4. **Metadata Extraction:** Added file metadata (size, mtime, SHA256) for a more robust snapshot.
5. **Project Reconstruction:** Added a `restorer` to recreate the original codebase from the flat text snapshot (with path validation to prevent path traversal attacks).

## 3. Current State & Progress
- The flattening side is robust, modular, and well-tested (`test_flattener.py`). It correctly handles recursive traversal, metadata, and gitignores.
- The `restorer.py` is currently tightly coupled to the `plain` format output. It hardcodes string matches (e.g., `----- FILE: `) and does not cleanly handle `markdown` or `json` formats out of the box.
- Test coverage (via `pytest`) passes successfully across all core logic (5 items passed in ~0.03s).

## 4. Risks & Technical Debt
- **Restorer Coupling:** The restorer logic breaks the Formatter abstraction. If a user creates a snapshot in `markdown` or `json`, `restore` will currently fail to parse it. 
- **Missing Common LLM Format:** XML is a widely preferred format for providing context to Claude/Anthropic and other LLMs, but is currently absent.

## 5. Next Steps & Direction
**Immediate Focus:**
1. **New Feature:** Implement an `XMLFormatter` to support LLMs that perform better with XML tags (e.g., `<file path="...">`).

**Future Roadmap:**
1. Refactor the `restorer.py` into a modular `Parser/Restorer` protocol that pairs with `Formatter`, allowing safe reconstruction from Markdown, JSON, and XML snapshots.
2. Add comprehensive E2E tests for the full Flatten -> Restore cycle for all formats.
