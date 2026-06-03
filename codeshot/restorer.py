import hashlib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from codeshot.parsers import PARSERS, UnsupportedSnapshotFormatError, detect_snapshot_format
from codeshot.snapshot import (
    DirectoryEntry,
    ErrorEntry,
    FileEntry,
    SkippedEntry,
    SnapshotDocument,
    SnapshotEntry,
)


@dataclass(frozen=True)
class RestoreOptions:
    format_name: str | None = None
    verify_hashes: bool = True
    overwrite: bool = True


@dataclass(frozen=True)
class RestoreResult:
    files_written: int
    directories_created: int
    skipped_entries: int
    error_entries: int


class SecurityError(Exception):
    pass


class RestoreIntegrityError(Exception):
    pass


def is_safe_path(base_dir: Path, target_path: Path) -> bool:
    """
    Ensure the target path resolves inside the base directory.
    """
    try:
        resolved_target = target_path.resolve()
        resolved_base = base_dir.resolve()
        return resolved_base in resolved_target.parents or resolved_target == resolved_base
    except Exception:
        return False


def restore_project(
    snapshot_file: Path,
    output_dir: Path,
    options: RestoreOptions | None = None,
) -> RestoreResult:
    """
    Restore a project directory from a supported snapshot format.
    """
    restore_options = options or RestoreOptions()
    snapshot_file = snapshot_file.resolve()
    output_dir = output_dir.resolve()

    if not snapshot_file.exists() or not snapshot_file.is_file():
        raise FileNotFoundError(f"Snapshot file not found: {snapshot_file}")

    parser_format = restore_options.format_name
    if parser_format in (None, "auto"):
        parser_format = detect_snapshot_format(snapshot_file)

    parser_class = PARSERS.get(parser_format)
    if parser_class is None:
        raise UnsupportedSnapshotFormatError(
            f"Restore format '{parser_format}' is not supported. "
            "Supported restore formats are: plain, json, xml. "
            "Markdown is generation-only."
        )

    document = parser_class().parse(snapshot_file)
    _validate_document_before_writing(document, output_dir, restore_options)

    output_dir.mkdir(parents=True, exist_ok=True)

    files_written = 0
    directories_created = 0
    skipped_entries = 0
    error_entries = 0

    for entry in document.entries:
        if isinstance(entry, DirectoryEntry):
            _entry_target_path(output_dir, entry.path).mkdir(parents=True, exist_ok=True)
            directories_created += 1
        elif isinstance(entry, FileEntry):
            target_path = _entry_target_path(output_dir, entry.path)
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(entry.content, encoding="utf-8")
            files_written += 1
        elif isinstance(entry, SkippedEntry):
            skipped_entries += 1
        elif isinstance(entry, ErrorEntry):
            error_entries += 1

    return RestoreResult(
        files_written=files_written,
        directories_created=directories_created,
        skipped_entries=skipped_entries,
        error_entries=error_entries,
    )


def _validate_document_before_writing(
    document: SnapshotDocument,
    output_dir: Path,
    options: RestoreOptions,
) -> None:
    for entry in document.entries:
        _validate_entry_path(output_dir, entry)
        if isinstance(entry, FileEntry):
            _validate_file_entry(entry, output_dir, options)


def _validate_entry_path(output_dir: Path, entry: SnapshotEntry) -> None:
    _entry_target_path(output_dir, entry.path)


def _validate_file_entry(entry: FileEntry, output_dir: Path, options: RestoreOptions) -> None:
    target_path = _entry_target_path(output_dir, entry.path)

    if not options.overwrite and target_path.exists():
        raise FileExistsError(f"Restore target already exists: {target_path}")

    if options.verify_hashes and entry.metadata.sha256:
        actual_hash = hashlib.sha256(entry.content.encode("utf-8")).hexdigest()
        if actual_hash != entry.metadata.sha256.lower():
            raise RestoreIntegrityError(
                f"SHA-256 mismatch for {entry.path}: expected "
                f"{entry.metadata.sha256}, got {actual_hash}"
            )


def _entry_target_path(output_dir: Path, logical_path: PurePosixPath) -> Path:
    if logical_path.is_absolute():
        raise SecurityError(f"Absolute restore path rejected: {logical_path}")

    parts = logical_path.parts
    if not parts:
        raise SecurityError("Empty restore path rejected.")

    if any(part in {"", ".", ".."} or "\x00" in part for part in parts):
        raise SecurityError(f"Unsafe restore path rejected: {logical_path}")

    target_path = output_dir.joinpath(*parts)
    if not is_safe_path(output_dir, target_path):
        raise SecurityError(f"Path traversal detected: {logical_path}")

    return target_path
