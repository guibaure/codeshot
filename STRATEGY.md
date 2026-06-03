# CodeShot Strategy Memo

## 1. Executive Summary

### Original purpose

CodeShot was created as a small Python command-line utility for flattening a
project directory into a single text snapshot. The intended use case is to make
a codebase readable by language models or by humans reviewing a project without
opening each file individually.

The project snapshots the current working-tree contents that pass its filters.
It is not a Git history exporter, and `.git/` is ignored by default.

### Current state

The repository is an early-stage but coherent Python package. The core
flattening path is modular and supports four output formats:

- plain text;
- Markdown;
- JSON;
- XML.

The restore path exists, but it is intentionally limited to the original plain
text format. JSON, XML, and Markdown snapshots are generated but are not
round-trippable through the current restorer.

### Main achievements

- A console command is exposed through `pyproject.toml`.
- Directory traversal, ignore handling, file-size limits, text detection, and
  metadata capture are implemented.
- Formatting is abstracted through a `Formatter` protocol.
- Plain, Markdown, JSON, and XML formatters are registered in
  `codeshot/formats.py`.
- A plain-format restorer exists and includes path traversal protection.
- Tests cover basic flattening, `.gitignore` filtering, XML generation, plain
  restoration, and path-safety checks.

### Main remaining work

- Bring documentation up to the current CLI surface, especially `flatten`,
  `restore`, `--format`, and the plain-only restore limitation.
- Harden XML generation so attributes and CDATA content are always valid XML.
- Add a parser/restorer abstraction, with JSON restoration as the strongest
  first candidate for reliable round trips.
- Expand tests around skipped files, unsupported restore formats, malformed
  snapshots, delimiter collisions, special characters, and deterministic output.
- Reassess the Python `>=3.14` requirement unless the project deliberately
  targets only that runtime.

### Main risks

- Restoration is coupled to delimiter-based plain text and can be confused by
  file contents that look like end markers.
- XML output may be invalid for paths, project names, reasons, or content that
  contain XML-sensitive characters.
- README documentation is behind the implementation, which can mislead users.
- Metadata is captured but not verified on restore.
- The Python version requirement may unnecessarily restrict adoption.

### Overall assessment

CodeShot is on track as a compact snapshot-generation tool. Its strongest
design decision is separating traversal from formatting. The largest gap is the
asymmetry between multi-format generation and plain-only restoration. The next
engineering priority should be correctness and round-trip reliability, not
adding more output formats.

## 2. Original Intent

### Problem the project was meant to solve

Developers often need to share a project with a language model or reviewer in a
single readable artefact. Manually copying file trees is error-prone and noisy,
especially when dependency directories, build outputs, binary files, and large
files are present.

CodeShot addresses this by walking a directory and writing a filtered snapshot
containing structure, file contents, and metadata.

### Intended outcome

The intended outcome is a deterministic, readable snapshot of the current
project state. The snapshot should be practical for:

- language-model context sharing;
- human review;
- audit of selected source files;
- limited reconstruction where a supported restore format is used.

### Success criteria

The project succeeds if it can:

- traverse a project directory predictably;
- respect `.gitignore`, default ignores, and user-supplied ignores;
- skip binary or oversized files safely;
- emit readable and machine-readable formats;
- avoid including generated output recursively;
- restore supported snapshots without writing outside the output directory;
- provide tests that specify normal, edge, and hostile input behaviour.

### Whether the intent has changed

The core intent has not changed. The project still centres on current-state
codebase snapshots. It has expanded from one-way flattening into partial
round-trip restoration, but this is an extension of the original goal rather
than a change in direction.

## 3. Project Evolution

### Major phases

1. **Initial flattener**

   The project began with a CLI-oriented directory-to-text workflow. The early
   shape appears to include `codeshot/cli.py`, `codeshot/flattener.py`,
   `codeshot/filters.py`, and `codeshot/formats.py`.

2. **Filesystem hygiene**

   Ignore handling was added through `pathspec`, using `.gitignore` plus common
   default exclusions such as `.git/`, `.venv/`, `node_modules/`, `dist/`, and
   `build/`.

3. **Snapshot quality**

   The flattener now records file size, modification time, and SHA-256 hashes.
   It also skips large files and files that are not probably UTF-8 text.

4. **Formatter abstraction**

   The `Formatter` protocol separated traversal from representation. This
   enabled plain, Markdown, JSON, and XML outputs without changing the traversal
   algorithm.

5. **Partial restoration**

   `codeshot/restorer.py` added reconstruction from the original plain format.
   It includes an explicit path-safety check to prevent snapshot entries from
   escaping the restore directory.

### Scope changes

The main scope expansion is restoration. This changes CodeShot from a pure
export tool into a partial reconstruction tool. That shift raises stricter
requirements around parsing, schema stability, path handling, metadata
verification, and hostile input handling.

### Design decisions

- Use `argparse` for a minimal CLI.
- Use `pathspec` rather than hand-rolled `.gitignore` parsing.
- Keep traversal in `flatten_project` and delegate output to formatter classes.
- Use a formatter registry to define supported output formats.
- Keep the restore implementation narrow and support only the plain format for
  now.

### Deferred or changed work

- XML formatting has already been implemented, although earlier strategy notes
  described it as missing.
- Multi-format restoration is deferred.
- XML hardening is deferred.
- Hash verification on restore is deferred.
- Documentation has not yet caught up with the current CLI and format registry.

## 4. Completed Work

### Packaging and command entry point

- **Purpose:** Make CodeShot installable and runnable as a command.
- **Concrete outputs:** `pyproject.toml` defines the `codeshot` package,
  Hatchling build backend, `pathspec` dependency, `pytest` development
  dependency, and `codeshot = "codeshot.cli:main"` console script.
- **Evidence of completion:** `pyproject.toml`.
- **Current status:** Complete with limitations.
- **Remaining limitations:** Python `>=3.14` may be unnecessarily restrictive;
  no CI, lint, static typing, or coverage configuration is present in this
  snapshot.

### CLI command surface

- **Purpose:** Provide user-facing flatten and restore operations.
- **Concrete outputs:** `flatten` and `restore` subcommands, backward-compatible
  shorthand for flattening, output path selection, format selection, ignore
  options, and file-size limits.
- **Evidence of completion:** `codeshot/cli.py`.
- **Current status:** Complete with limitations.
- **Remaining limitations:** Error handling catches broad exceptions; README
  does not fully document the current CLI; restore has no explicit format flag.

### Ignore and text detection

- **Purpose:** Exclude irrelevant or unsafe content from snapshots.
- **Concrete outputs:** `.gitignore` integration, default ignores, additional
  ignore rules, and a UTF-8 text probe.
- **Evidence of completion:** `codeshot/filters.py`,
  `tests/test_flattener.py`.
- **Current status:** Complete with limitations.
- **Remaining limitations:** Unreadable `.gitignore` files are silently ignored;
  text detection is intentionally simple; symlink policy is not documented.

### Core flattening engine

- **Purpose:** Traverse a directory and emit snapshot entries through a
  formatter.
- **Concrete outputs:** `flatten_project` validates input, avoids including its
  own output file, sorts traversal results, skips ignored/large/binary files,
  captures metadata, and emits files, directories, skips, and read errors.
- **Evidence of completion:** `codeshot/flattener.py`,
  `tests/test_flattener.py`.
- **Current status:** Complete with limitations.
- **Remaining limitations:** Large files are read as full text when accepted;
  metadata timestamps are raw epoch floats; hashes are computed from decoded
  UTF-8 content rather than original bytes.

### Formatter abstraction and outputs

- **Purpose:** Decouple traversal from snapshot representation.
- **Concrete outputs:** `Formatter` protocol, `FileMetadata`, and registered
  plain, Markdown, JSON, and XML formatters.
- **Evidence of completion:** `codeshot/formats.py`,
  `tests/test_formats.py`.
- **Current status:** Complete with limitations.
- **Remaining limitations:** No schema version exists; XML is not safely escaped;
  JSON streaming is manually comma-managed; Markdown and XML are not restorable.

### Plain-format restoration

- **Purpose:** Reconstruct files from the original plain snapshot format.
- **Concrete outputs:** `restore_project`, `is_safe_path`, and `SecurityError`.
- **Evidence of completion:** `codeshot/restorer.py`,
  `tests/test_restorer.py`.
- **Current status:** Partially implemented.
- **Remaining limitations:** Plain-only; delimiter-based parser; no metadata or
  hash verification; malformed snapshots are not comprehensively handled.

### Test suite

- **Purpose:** Specify core behaviour and guard basic regressions.
- **Concrete outputs:** Tests for flattening, ignore rules, XML formatting,
  path safety, plain restoration, and path traversal rejection.
- **Evidence of completion:** `tests/test_flattener.py`,
  `tests/test_formats.py`, `tests/test_restorer.py`.
- **Current status:** Complete with limitations.
- **Remaining limitations:** Coverage is narrow and mainly happy-path focused.

## 5. Current State

### Workstream classification

- **Flattening:** Complete with limitations.
- **Ignore handling:** Complete with limitations.
- **Plain formatter:** Complete with limitations.
- **Markdown formatter:** Complete with limitations.
- **JSON formatter:** Complete with limitations.
- **XML formatter:** Requires validation and hardening.
- **Plain restoration:** Partially implemented.
- **Multi-format restoration:** Not started.
- **Documentation:** Partially implemented and stale.
- **Quality tooling:** Not started.
- **Security hardening:** In progress through path traversal checks, but at risk
  around parsing and XML generation.

### Facts

- The formatter registry includes `plain`, `markdown`, `json`, and `xml`.
- The CLI exposes `--format` for flattening.
- The restore command help describes a plain text snapshot file.
- The restorer rejects JSON, XML, and Markdown-like snapshots by first-line
  detection.
- `.git/` is part of `DEFAULT_IGNORES`.

### Inferences

- The project likely added XML after an earlier strategy memo was written.
- JSON is the strongest next restoration candidate because it is structured and
  less vulnerable to delimiter collisions than the plain format.
- The current README was written before the explicit subcommand and multi-format
  CLI surface were fully documented.

## 6. Remaining Work

### Documentation alignment

- **What must be done:** Update README usage for `flatten`, shorthand flattening,
  `restore`, `--format`, available formats, and plain-only restore support.
- **Why it matters:** Users should not need to inspect source code to understand
  supported operations.
- **Dependencies:** None.
- **Risk if not completed:** Users may generate unsupported restore formats or
  miss existing capabilities.
- **Recommended next step:** Update README before adding new user-facing
  behaviour.

### XML correctness hardening

- **What must be done:** Escape XML attributes, handle `]]>` in content, and
  validate output with `xml.etree.ElementTree` tests.
- **Why it matters:** Generated XML should be parseable for all valid project
  paths and text contents.
- **Dependencies:** None; standard library XML helpers are sufficient.
- **Risk if not completed:** Snapshots can become invalid or misleading when
  names or contents include XML-sensitive characters.
- **Recommended next step:** Add failing tests for attribute escaping and CDATA
  termination, then harden `XmlFormatter`.

### Parser and restorer abstraction

- **What must be done:** Introduce a parser abstraction parallel to
  `Formatter`, implement plain and JSON parsers, and route restore through
  explicit format detection or a CLI format option.
- **Why it matters:** Round-trip behaviour needs stable contracts rather than
  hard-coded delimiter scanning.
- **Dependencies:** Agreement on snapshot schema and supported restore formats.
- **Risk if not completed:** The project will continue to generate more formats
  than it can safely restore.
- **Recommended next step:** Implement JSON restore first, while preserving
  existing plain restore behaviour.

### Metadata verification

- **What must be done:** Decide whether restore should verify SHA-256 metadata
  and report mismatches.
- **Why it matters:** Metadata is currently emitted but not used to validate
  reconstruction.
- **Dependencies:** Parser support and clear handling of legacy snapshots.
- **Risk if not completed:** Corrupt or partially parsed restore output may go
  unnoticed.
- **Recommended next step:** Add metadata parsing for restorable formats and
  make verification opt-in or fail-fast after compatibility is assessed.

### Edge-case testing

- **What must be done:** Add tests for large files, binary files, output self
  skipping, unsupported restore formats, malformed snapshots, delimiter
  collisions, XML special characters, and deterministic ordering.
- **Why it matters:** These behaviours are important for a filesystem tool and
  are currently weakly specified.
- **Dependencies:** None.
- **Risk if not completed:** Regressions may pass the current test suite.
- **Recommended next step:** Add focused regression tests before refactoring the
  restorer.

### Runtime and tooling review

- **What must be done:** Reassess `requires-python = ">=3.14"` and consider
  adding linting, static checks, coverage, and CI.
- **Why it matters:** Adoption and maintainability depend on predictable runtime
  support and repeatable validation.
- **Dependencies:** Decision on supported Python versions.
- **Risk if not completed:** Contributors may be unable to run the package, and
  quality checks remain local and informal.
- **Recommended next step:** Confirm the minimum Python features required by the
  code and lower the requirement if no Python 3.14-only feature is used.

## 7. Risks and Open Questions

### Technical risks

- Plain restore can misparse content containing delimiter-like lines.
- XML can be malformed by unescaped attributes or CDATA terminators.
- JSON lacks a schema version, so future compatibility is ambiguous.
- Raw floating-point modification times are not ideal for human review or stable
  schema design.
- Full-file reads can be inefficient for large accepted files.

### Operational risks

- The README does not document all commands and options.
- There is no visible CI configuration in this snapshot.
- There is no documented release or compatibility policy.

### Architectural risks

- Formatting has an interface, but parsing/restoration does not.
- Restore behaviour is coupled to `PlainFormatter` output details.
- A future format change could silently break restoration without schema
  versioning.

### Validation risks

- Current tests cover representative happy paths but not many hostile or edge
  cases.
- XML tests check string fragments rather than full parseability.
- Unsupported restore format rejection is implemented but not tested.

### Scope risks

- The project may drift from a simple snapshot tool into a broader archive,
  restore, or version-control system unless boundaries are explicit.
- Git history capture is out of scope today and should remain explicit if users
  request it.

### Dependency risks

- `pathspec` is an appropriate dependency for `.gitignore` semantics.
- Adding parsing, XML, linting, or CI support should prefer the Python standard
  library and existing tooling before introducing new runtime dependencies.

### Strategic open questions

- Should restoration be a first-class objective or a secondary convenience?
- Which formats are intended to be round-trippable?
- Should snapshots include a schema/version field?
- Should restore verify hashes by default?
- Should CodeShot support Python versions below 3.14?
- Should symlinks be skipped, followed, or represented explicitly?

## 8. Status Matrix

| Workstream | Current status | Evidence | Remaining work | Risk level | Recommended next action |
| --- | --- | --- | --- | --- | --- |
| Packaging | Complete with limitations | `pyproject.toml`, `uv.lock` | Review Python version; add quality tooling | Medium | Confirm supported Python baseline |
| CLI flatten | Complete with limitations | `codeshot/cli.py` | Improve docs and error taxonomy | Low | Update README usage |
| CLI restore | Partially implemented | `codeshot/cli.py`, `codeshot/restorer.py` | Add format selection or detection strategy | Medium | Document plain-only restore |
| Ignore handling | Complete with limitations | `codeshot/filters.py`, `tests/test_flattener.py` | Test defaults and unreadable `.gitignore` behaviour | Low | Add focused filter tests |
| Text detection | Complete with limitations | `codeshot/filters.py` | Define binary and encoding edge cases | Medium | Add binary and decode tests |
| Core flattening | Complete with limitations | `codeshot/flattener.py` | Test skipped files, self-skip, ordering, symlinks | Medium | Add regression tests |
| Plain output | Complete with limitations | `PlainFormatter` | Address delimiter collision or document limitation | Medium | Add collision test before parser refactor |
| Markdown output | Complete with limitations | `MarkdownFormatter` | Document non-restorable status | Low | Update README |
| JSON output | Complete with limitations | `JsonFormatter` | Add schema version; support restore | Medium | Implement JSON parser after tests |
| XML output | Requires validation | `XmlFormatter`, `tests/test_formats.py` | Escape attributes; handle CDATA; parse-test output | High | Harden XML formatter |
| Plain restore | Partially implemented | `codeshot/restorer.py`, `tests/test_restorer.py` | Handle malformed input; verify metadata; avoid delimiter ambiguity | High | Introduce parser abstraction |
| Multi-format restore | Not started | No parser registry exists | JSON restore first; defer Markdown/XML unless required | High | Design parser protocol |
| Documentation | Partially implemented | `README.md`, this memo | Align with current CLI and limitations | Medium | Update README |
| CI and quality gates | Not started | No CI files in snapshot | Add test, lint, and optional type checks | Medium | Define minimal validation pipeline |

## 9. Recommended Next Steps

### Immediate next steps

1. Update README to reflect the current CLI and format support.
2. Add tests proving that XML output is parseable under special-character
   project names, paths, reasons, and contents.
3. Harden `XmlFormatter` using standard library XML escaping and safe CDATA
   handling.
4. Add tests for unsupported restore format rejection.

### Short-term priorities

1. Define a snapshot schema version for JSON and XML outputs.
2. Introduce a `SnapshotParser` protocol.
3. Implement JSON restoration with path traversal protection.
4. Add flatten-to-restore round-trip tests for plain and JSON snapshots.
5. Add tests for large-file skipping, binary-file skipping, and output self-skip.

### Medium-term priorities

1. Decide whether restore should verify metadata hashes by default.
2. Improve CLI error taxonomy so user errors and internal failures are
   distinguishable.
3. Review Python version support and lower the minimum if no Python 3.14-only
   feature is required.
4. Add CI, coverage reporting, and optional static analysis.
5. Document symlink policy.

### Deferred or optional work

1. Markdown restoration, because Markdown is primarily a human-readable output
   and is not the best restore substrate.
2. XML restoration, until XML generation is hardened and schema expectations are
   explicit.
3. Git history export, unless the project intentionally expands beyond
   current-state snapshots.
4. Archive packaging, compression, or binary-file embedding, because they would
   materially expand the project scope.

## 10. Final Assessment

CodeShot is on track for a focused current-state code snapshot utility. The
implementation is small, readable, and organised around a sound formatter
interface. The project has already moved beyond its original plain-text output
by adding Markdown, JSON, XML, metadata, and partial restoration.

The largest gap is round-trip reliability. The tool can generate four formats
but restore only one, and that one relies on delimiter parsing rather than a
stable structured schema.

The largest immediate risk is XML correctness, because the XML formatter is
registered and user-accessible but does not yet safely escape all generated XML.
The largest strategic risk is allowing restoration to grow without a parser
interface, schema versioning, and explicit format support boundaries.

The next step should be to align documentation with reality, harden XML, then
introduce structured parser support starting with JSON. This preserves the
project's minimal design while moving it towards reproducible, testable, and
maintainable snapshot round trips.
