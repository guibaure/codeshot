from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal


@dataclass(frozen=True)
class FileMetadata:
    size: int | None = None
    mtime: float | None = None
    sha256: str | None = None


@dataclass(frozen=True)
class FileEntry:
    type: Literal["file"]
    path: PurePosixPath
    content: str
    metadata: FileMetadata


@dataclass(frozen=True)
class DirectoryEntry:
    type: Literal["directory"]
    path: PurePosixPath


@dataclass(frozen=True)
class SkippedEntry:
    type: Literal["skipped"]
    path: PurePosixPath
    reason: str


@dataclass(frozen=True)
class ErrorEntry:
    type: Literal["error"]
    path: PurePosixPath
    message: str


SnapshotEntry = FileEntry | DirectoryEntry | SkippedEntry | ErrorEntry


@dataclass(frozen=True)
class SnapshotDocument:
    project_name: str | None
    format_name: str
    entries: tuple[SnapshotEntry, ...]
