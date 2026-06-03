# CodeShot Strategy Memo

## 1. Executive Summary

### Original purpose

CodeShot was created as a compact Python CLI for flattening a project directory
into a single readable snapshot file. The primary use case is to share current
codebase context with language models or humans without manually copying every
file.

CodeShot snapshots the current filesystem state only. It does not export Git
commit history, branches, tags, deleted files, previous versions, authorship
history, or commit messages.

### Current state

CodeShot is now a format-aware snapshot system with paired formatting and
parsing abstractions for formats that are intended to restore safely.

The project can generate:

- plain text;
- Markdown;
- JSON;
- XML.

The project can restore:

- plain text;
- JSON;
- XML.

Markdown is intentionally generation-only. JSON is the recommended round-trip
format because it is structured, schema-versioned, and avoids plain delimiter
parsing.

### Main achievements

- `Formatter` still owns output rendering.
- `SnapshotParser` now owns input parsing for restorable formats.
- `SnapshotDocument` and shared snapshot entry models centralise parsed data.
- `restore_project()` is format-agnostic and restores from parsed documents.
- JSON output includes `schema_version = 1`.
- JSON parsing accepts older snapshots without `schema_version`.
- XML output is escaped and parseable by the standard library XML parser.
- XML parsing and XML round-trip restoration are implemented.
- Restore validates every snapshot path before writing.
- Restore rejects absolute paths, empty paths, `..` traversal, and resolved
  paths outside the output directory.
- Restore verifies SHA-256 metadata before writing when hashes are available.
- CLI restore supports `--format auto/plain/json/xml`.
- README documents generation support, restore support, Markdown limitations,
  JSON recommendation, and the current-state-not-Git-history boundary.
- Tests now cover parser detection, plain/JSON/XML parsing, XML safety,
  round-trips, CLI behaviour, skipped files, traversal rejection, and hash
  mismatch rejection.
- Coverage is configured as a development dependency with branch measurement,
  `codeshot` as the measured source package, and a 100% fail-under threshold.
- The current measured package coverage is 100% line coverage and 100% branch
  coverage across all `codeshot` modules.

### Main remaining work

- Add CI, linting, and static typing gates in a dedicated quality branch.
- Reassess `requires-python = ">=3.14"` unless Python 3.14-only support is
  intentional.
- Decide whether plain no-trailing-newline round trips should be fixed by a
  versioned plain format or documented as a legacy limitation.
- Document symlink policy.
- Consider richer restore reporting for skipped and error entries.

### Main risks

- Plain format remains delimiter-based and is less robust than JSON.
- Markdown is not restorable and should remain presentation-only unless a new
  machine-readable embedded representation is designed.
- Binary and oversized files are intentionally skipped and are not restored.
- Only UTF-8 text files are included.
- No CI, lint, or static type-checking gate is present in this snapshot.

### Overall assessment

The project is on track. The largest architectural gap identified earlier,
plain-only hardcoded restoration, has been addressed. The largest remaining
engineering gap is production readiness beyond tests: repeatable CI, linting,
and static typing gates are not yet configured.

## 2. Original Intent

### Problem the project was meant to solve

Developers need a reproducible way to package selected source files into a
single readable artefact for review. A naive directory dump is noisy because it
can include dependency folders, build artefacts, binary files, large files, and
generated output.

### Intended outcome

The intended outcome is a deterministic snapshot of included UTF-8 text files,
directory entries, skipped entries, errors, and metadata.

The snapshot should support:

- language-model context sharing;
- human review;
- machine parsing for structured formats;
- safe restoration for formats explicitly marked as restorable.

### Success criteria

CodeShot succeeds if it can:

- traverse a project directory predictably;
- respect `.gitignore`, default ignores, and user-supplied ignores;
- skip binary and oversized files safely;
- emit truthful plain, Markdown, JSON, and XML snapshots;
- restore plain, JSON, and XML snapshots safely;
- reject Markdown restore truthfully;
- reject malicious paths before writing;
- verify hashes when metadata exists;
- keep documentation aligned with actual behaviour;
- maintain a focused, low-complexity architecture.

### Whether the intent has changed

The original intent has not changed. The project remains a current-state
snapshot tool. The restoration capability is an extension of the original goal,
not a shift into version control, archival storage, or Git history export.

## 3. Project Evolution

### Major phases

1. **Initial flattener**

   The project began as a directory-to-text CLI with traversal, ignore filtering,
   and plain output.

2. **Filesystem hygiene**

   `.gitignore` support was introduced through `pathspec`, with default ignores
   for `.git/`, virtual environments, dependency directories, build output, and
   cache directories.

3. **Snapshot metadata**

   File size, modification time, and SHA-256 metadata were added. The flattener
   also skips files that are too large or are not probably UTF-8 text.

4. **Formatter abstraction**

   `Formatter` decoupled traversal from representation. Plain, Markdown, JSON,
   and XML output are now registered through `FORMATTERS`.

5. **Initial restoration**

   The first restorer parsed plain snapshots directly inside `restorer.py`.
   It included path traversal protection but coupled restoration to the plain
   formatter's markers.

6. **Parser/restorer symmetry**

   The current implementation introduces shared snapshot models, a parser
   protocol, parser registry, format detection, plain/JSON/XML parsers, and a
   format-agnostic restorer.

7. **Measured coverage gate**

   Coverage was added as a development dependency and configured to measure
   line and branch coverage for the `codeshot` package with `fail_under = 100`.
   Targeted edge tests now cover CLI errors, parser failures, formatter
   branches, filter edge cases, flattener validation and read errors, restorer
   path safety, and defensive restore paths.

### Scope changes

The main scope expansion is safe restoration from structured formats. This adds
contracts around schema versions, parser validation, path safety, hash
verification, and CLI truthfulness.

### Design decisions

- Keep traversal in `flatten_project()`.
- Keep output rendering in concrete `Formatter` implementations.
- Parse snapshots into `SnapshotDocument` before restoring.
- Keep concrete parsers free of filesystem writes.
- Keep `restore_project()` responsible for parser selection, validation, and
  safe filesystem writes.
- Use JSON as the canonical machine round-trip format.
- Treat Markdown as presentation-only.
- Use standard library XML escaping and parsing rather than adding dependencies.

### Deferred or changed work

- Ruff, MyPy, and CI remain deferred to avoid mixing further tooling adoption
  with the coverage-focused test branch.
- Markdown restoration is deferred because robust Markdown parsing would add
  complexity without improving the recommended round-trip path.
- Git history export remains out of scope.

## 4. Completed Work

### Shared snapshot model

- **Purpose:** Give parsers and restorers one common representation.
- **Concrete outputs:** `FileMetadata`, `FileEntry`, `DirectoryEntry`,
  `SkippedEntry`, `ErrorEntry`, `SnapshotEntry`, and `SnapshotDocument`.
- **Evidence of completion:** `codeshot/snapshot.py`.
- **Current status:** Complete.
- **Remaining limitations:** No formal external schema file exists yet.

### Formatter layer

- **Purpose:** Render flattened traversal events into output files.
- **Concrete outputs:** `Formatter`, `PlainFormatter`, `MarkdownFormatter`,
  `JsonFormatter`, `XmlFormatter`, and `FORMATTERS`.
- **Evidence of completion:** `codeshot/formats.py`.
- **Current status:** Complete with limitations.
- **Remaining limitations:** Plain format remains delimiter-based; Markdown is
  presentation-only.

### JSON format

- **Purpose:** Provide the canonical structured round-trip format.
- **Concrete outputs:** JSON schema version, parser validation, legacy v0
  compatibility, and round-trip tests.
- **Evidence of completion:** `JsonFormatter`, `JsonSnapshotParser`,
  `tests/test_parsers.py`, `tests/test_roundtrip.py`.
- **Current status:** Complete with limitations.
- **Remaining limitations:** Schema is implemented in code but not yet published
  as a standalone JSON Schema document.

### XML format

- **Purpose:** Provide structured LLM-friendly snapshots that are also
  restorable.
- **Concrete outputs:** XML schema version, escaped attributes, escaped text
  content, standard library parser, and XML round-trip tests.
- **Evidence of completion:** `XmlFormatter`, `XmlSnapshotParser`,
  `tests/test_formats.py`, `tests/test_parsers.py`, `tests/test_roundtrip.py`.
- **Current status:** Complete with limitations.
- **Remaining limitations:** No standalone XML schema exists; XML is less
  convenient than JSON for automated tooling.

### Plain format

- **Purpose:** Preserve legacy human-readable snapshots and restoration.
- **Concrete outputs:** `PlainFormatter`, `PlainSnapshotParser`, legacy restore
  compatibility, malformed plain snapshot tests.
- **Evidence of completion:** `codeshot/formats.py`, `codeshot/parsers.py`,
  `tests/test_parsers.py`, `tests/test_restorer.py`, `tests/test_roundtrip.py`.
- **Current status:** Complete with limitations.
- **Remaining limitations:** Delimiter collision remains possible if file
  content contains the exact end marker for that file; files without trailing
  newlines are less reliable in plain round trips.

### Parser abstraction

- **Purpose:** Give restoration the same abstraction level as formatting.
- **Concrete outputs:** `SnapshotParser`, `PlainSnapshotParser`,
  `JsonSnapshotParser`, `XmlSnapshotParser`, `PARSERS`, and
  `detect_snapshot_format()`.
- **Evidence of completion:** `codeshot/parsers.py`.
- **Current status:** Complete.
- **Remaining limitations:** Markdown is intentionally absent from `PARSERS`.

### Format-agnostic restoration

- **Purpose:** Restore safely from parsed documents rather than raw format
  markers.
- **Concrete outputs:** `RestoreOptions`, `RestoreResult`,
  `RestoreIntegrityError`, parser selection, pre-write path validation, pre-write
  hash verification, overwrite control.
- **Evidence of completion:** `codeshot/restorer.py`.
- **Current status:** Complete with limitations.
- **Remaining limitations:** Restore writes UTF-8 text only; skipped and error
  entries are counted but not materialised.

### CLI truthfulness

- **Purpose:** Expose actual generation and restore capabilities clearly.
- **Concrete outputs:** Testable `parse_arguments(argv)`, restore `--format`,
  truthful Markdown rejection, and structured restore success messages.
- **Evidence of completion:** `codeshot/cli.py`, `tests/test_cli.py`.
- **Current status:** Complete.
- **Remaining limitations:** CLI error taxonomy is improved but still compact.

### Documentation

- **Purpose:** Keep user-facing behaviour aligned with implementation.
- **Concrete outputs:** Updated README and this strategy memo.
- **Evidence of completion:** `README.md`, `STRATEGY.md`.
- **Current status:** Complete with limitations.
- **Remaining limitations:** No separate schema documentation or release notes.

### Test suite

- **Purpose:** Specify normal, edge, and hostile behaviours.
- **Concrete outputs:** Parser, formatter, restorer, flattener, round-trip, and
  CLI tests, plus focused coverage-edge tests for rare and defensive paths.
- **Evidence of completion:** `tests/test_parsers.py`,
  `tests/test_roundtrip.py`, `tests/test_cli.py`, `tests/test_formats.py`,
  `tests/test_restorer.py`, `tests/test_flattener.py`,
  `tests/test_coverage_edges.py`.
- **Current status:** Complete.
- **Remaining limitations:** Behavioural coverage remains broader than line
  coverage; Windows-specific path semantics and symlink policy still need
  explicit validation.

### Coverage gate

- **Purpose:** Make package coverage measurable and enforceable.
- **Concrete outputs:** `coverage[toml]` in the development dependency group,
  `[tool.coverage.run]`, `[tool.coverage.report]`, and a 100% fail-under gate.
- **Evidence of completion:** `pyproject.toml`, `uv.lock`, and `coverage report`
  showing 602 statements, zero missing lines, 188 branches, zero partial
  branches, and 100% total coverage.
- **Current status:** Complete.
- **Remaining limitations:** Coverage is a local gate until CI is added.

## 5. Current State

### Workstream classification

- **Flattening:** Complete with limitations.
- **Ignore handling:** Complete with limitations.
- **Plain formatting:** Complete with limitations.
- **Markdown formatting:** Complete; generation-only.
- **JSON formatting and parsing:** Complete with limitations.
- **XML formatting and parsing:** Complete with limitations.
- **Plain restoration:** Complete with legacy limitations.
- **JSON restoration:** Complete.
- **XML restoration:** Complete.
- **Markdown restoration:** Deferred.
- **Documentation:** Complete with limitations.
- **Coverage gate:** Complete.
- **Linting/static typing/CI:** Deferred.
- **Security validation:** Complete for current restore paths, with residual
  risks documented.

### Facts

- `FORMATTERS` includes `plain`, `markdown`, `json`, and `xml`.
- `PARSERS` includes `plain`, `json`, and `xml`.
- `detect_snapshot_format()` recognises Markdown but rejects it as
  generation-only.
- Restore supports `--format auto/plain/json/xml`.
- `.git/` remains ignored by default.
- JSON and XML output include `schema_version = 1`.
- Restore validates paths and hashes before writing files.
- Coverage is configured to fail below 100% measured line and branch coverage
  for the `codeshot` package.

### Inferences

- JSON should remain the primary round-trip format.
- Plain should be preserved for compatibility, not expanded into a complex
  archive format.
- Markdown should remain presentation-only unless a future design embeds a
  machine-readable representation.

## 6. Remaining Work

### Quality tooling and CI

- **What must be done:** Add Ruff, MyPy, and CI in a dedicated chore branch.
- **Why it matters:** Local tests pass, but production readiness requires
  repeatable automated validation.
- **Dependencies:** Dependency policy and lock-file update.
- **Risk if not completed:** Regression detection remains local and informal.
- **Recommended next step:** Create `chore/quality/tooling/ci-validation`.

### Coverage maintenance

- **What must be done:** Preserve the configured 100% line and branch coverage
  gate as new code is added.
- **Why it matters:** The current guarantee only remains meaningful if future
  changes add tests for every new observable branch and failure path.
- **Dependencies:** Developers must run `uv run coverage run -m pytest` and
  `uv run coverage report`.
- **Risk if not completed:** New code may reduce coverage or leave defensive
  paths untested.
- **Recommended next step:** Add this gate to CI once CI exists.

### Python version review

- **What must be done:** Confirm whether Python `>=3.14` is required.
- **Why it matters:** The current requirement may unnecessarily restrict users.
- **Dependencies:** Feature audit and desired support policy.
- **Risk if not completed:** Adoption may be limited.
- **Recommended next step:** Run the suite against candidate lower Python
  versions before changing `pyproject.toml`.

### Schema documentation

- **What must be done:** Document JSON and XML schema expectations separately.
- **Why it matters:** Parser compatibility will be easier to maintain as formats
  evolve.
- **Dependencies:** Agreement on schema stability and versioning policy.
- **Risk if not completed:** Format changes could become ambiguous.
- **Recommended next step:** Add `docs/snapshot-schema.md`.

### Plain legacy limitations

- **What must be done:** Decide whether to version a safer plain format or keep
  the current delimiter format as legacy.
- **Why it matters:** Plain can still collide with exact end markers in content.
- **Dependencies:** Decision on whether plain is for humans only or robust
  automation.
- **Risk if not completed:** Plain round trips remain less robust than JSON.
- **Recommended next step:** Keep JSON as the recommended machine format and
  document plain limitations.

### Symlink policy

- **What must be done:** Define whether symlinks are skipped, followed, or
  represented explicitly.
- **Why it matters:** Filesystem traversal semantics affect safety and
  reproducibility.
- **Dependencies:** Security and portability decision.
- **Risk if not completed:** Behaviour may be surprising on projects with
  symlinks.
- **Recommended next step:** Add tests that document current behaviour, then
  decide whether it should change.

## 7. Risks and Open Questions

### Technical risks

- Plain delimiter collision remains possible.
- Plain files without trailing newlines are not ideal for exact round trips.
- JSON and XML schemas are versioned in output but not documented externally.
- Metadata timestamps remain raw epoch floats.
- Accepted text files are read fully into memory.

### Operational risks

- No CI is present.
- No lint or type gates are configured.
- Coverage is configured locally, but not yet enforced by CI.
- Release workflow and compatibility policy are not documented.

### Architectural risks

- Future parser additions could reintroduce complexity if Markdown restoration
  is attempted without a structured embedded representation.
- Schema version handling must remain conservative to avoid silent incompatible
  restores.

### Validation risks

- Coverage is measured for the `codeshot` package, but coverage does not prove
  every possible behavioural, platform, or operational scenario.
- Platform-specific path behaviour, especially Windows path semantics, is not
  exhaustively tested.
- Symlink behaviour is not explicitly specified.

### Scope risks

- Git history export remains out of scope and should not be introduced without a
  separate design.
- Binary-file embedding would materially change the project from text snapshot
  tooling into archival packaging.

### Dependency risks

- Runtime dependencies remain minimal.
- Adding quality tooling should update `uv.lock` reproducibly and should not be
  mixed with unrelated runtime changes.

### Open questions

- Should JSON and XML schemas be documented as public contracts?
- Should restore materialise skipped entries as placeholder files or continue to
  count them only?
- Should hash verification be configurable from the CLI?
- Should the Python requirement be lowered after compatibility testing?
- Should plain snapshot compatibility include pre-metadata snapshots?

## 8. Status Matrix

| Workstream | Current status | Evidence | Remaining work | Risk level | Recommended next action |
| --- | --- | --- | --- | --- | --- |
| Packaging | Complete with limitations | `pyproject.toml`, `uv.lock` | Review Python version | Medium | Test lower Python versions |
| CLI flatten | Complete | `codeshot/cli.py`, `tests/test_cli.py` | None immediate | Low | Keep shorthand tests |
| CLI restore | Complete | `codeshot/cli.py`, `tests/test_cli.py` | Optional hash/overwrite flags | Low | Defer until needed |
| Shared models | Complete | `codeshot/snapshot.py` | External schema docs | Low | Add schema documentation |
| Formatters | Complete with limitations | `codeshot/formats.py` | Plain delimiter limitation | Medium | Prefer JSON for round trips |
| Parsers | Complete | `codeshot/parsers.py` | Markdown intentionally absent | Low | Preserve parser registry discipline |
| Restorer | Complete with limitations | `codeshot/restorer.py` | Richer reporting optional | Medium | Add CI enforcement |
| JSON round trip | Complete | `tests/test_roundtrip.py` | Standalone schema docs | Low | Document schema |
| XML round trip | Complete | `tests/test_formats.py`, `tests/test_roundtrip.py` | Standalone schema docs | Low | Document schema |
| Markdown | Deferred for restore | README, parser rejection tests | None for current phase | Low | Keep generation-only |
| Security tests | Complete for current restore paths | `tests/test_restorer.py` | More platform path cases | Medium | Add Windows/path edge tests |
| Documentation | Complete with limitations | `README.md`, `STRATEGY.md` | Release notes optional | Low | Keep in sync after changes |
| Coverage gate | Complete | `pyproject.toml`, `uv.lock`, `tests/test_coverage_edges.py` | Add CI enforcement | Medium | Include coverage in CI |
| Lint/type/CI gates | Deferred | No Ruff/MyPy/CI config | Add tooling and CI | High | Dedicated chore branch |

## 9. Recommended Next Steps

### Immediate next steps

1. Run the full test suite after every parser, formatter, or restorer change.
2. Keep README and CLI help in sync when format support changes.
3. Avoid adding Markdown restoration unless a structured representation is
   designed first.

### Short-term priorities

1. Add CI that runs `uv run coverage run -m pytest` and `uv run coverage report`.
2. Add Ruff and resolve lint findings.
3. Add MyPy or another static type-checking gate once annotations are stable.
4. Add schema documentation for JSON and XML snapshots.
5. Add symlink behaviour tests.

### Medium-term priorities

1. Review and potentially lower the Python version requirement.
2. Add platform-specific path validation tests.
3. Consider CLI flags for `--no-verify-hashes` and `--no-overwrite` if user
   workflows require them.

### Deferred or optional work

1. Markdown restoration.
2. Binary-file embedding.
3. Git history export.
4. Compression or archive packaging.
5. Public schema files if CodeShot remains primarily a local CLI.

## 10. Final Assessment

CodeShot is now aligned with its strategic direction. Existing formats are more
truthful, documented, safe, and round-trippable where appropriate. Restoration
now has comparable abstraction to formatting: parsers parse, the restorer
restores, and filesystem safety is centralised.

The largest remaining gap is not core architecture or package coverage; it is
production readiness beyond local validation. The project needs CI, linting,
and type checking to make this quality repeatable outside a developer machine.

The largest remaining technical risk is the legacy plain delimiter format. JSON
should remain the recommended round-trip format, while plain remains useful for
human-readable compatibility.

The next step should be a dedicated quality-tooling branch, followed by schema
documentation and a Python version compatibility review.
