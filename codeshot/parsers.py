import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath
from typing import Any, Protocol

from codeshot.snapshot import (
    DirectoryEntry,
    ErrorEntry,
    FileEntry,
    FileMetadata,
    SkippedEntry,
    SnapshotDocument,
    SnapshotEntry,
)

SUPPORTED_SCHEMA_VERSION = 1


class SnapshotParseError(ValueError):
    pass


class UnsupportedSnapshotFormatError(SnapshotParseError):
    pass


class SnapshotParser(Protocol):
    format_name: str

    def parse(self, snapshot_file: Path) -> SnapshotDocument: ...


_PLAIN_METADATA_PATTERN = re.compile(
    r"^Size: (?P<size>\d+) bytes \| Mtime: (?P<mtime>[^|]+) \| SHA256: (?P<sha256>\S+)$"
)
_SKIPPED_PATTERN = re.compile(r"^----- SKIPPED (?P<reason>.+) FILE: (?P<path>.+) -----$")
_SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")


def detect_snapshot_format(snapshot_file: Path) -> str:
    try:
        content = snapshot_file.read_text(encoding="utf-8")
    except OSError as error:
        raise SnapshotParseError(f"Could not read snapshot file: {snapshot_file}") from error

    stripped_content = content.lstrip()
    if not stripped_content:
        raise UnsupportedSnapshotFormatError("Snapshot file is empty.")

    first_line = content.splitlines()[0] if content else ""
    first_non_empty_line = next(
        (line.strip() for line in content.splitlines() if line.strip()),
        "",
    )

    if stripped_content[0] == "{":
        return "json"
    if first_non_empty_line.startswith("<?xml") or first_non_empty_line.startswith("<project"):
        return "xml"
    if first_line.startswith("# Project snapshot:"):
        return "plain"
    if first_line.startswith("# Project:"):
        raise UnsupportedSnapshotFormatError(
            "Markdown snapshots are generation-only and cannot be restored."
        )

    raise UnsupportedSnapshotFormatError("Unsupported snapshot format.")


class PlainSnapshotParser:
    format_name = "plain"

    def parse(self, snapshot_file: Path) -> SnapshotDocument:
        try:
            lines = snapshot_file.read_text(encoding="utf-8").splitlines(keepends=True)
        except OSError as error:
            raise SnapshotParseError(f"Could not read snapshot file: {snapshot_file}") from error

        first_non_empty_line = next((line for line in lines if line.strip()), "")
        if not first_non_empty_line.startswith("# Project snapshot:"):
            raise SnapshotParseError("Plain snapshots must start with '# Project snapshot:'.")

        project_name = self._parse_project_name(lines)
        entries: list[SnapshotEntry] = []
        index = 0

        while index < len(lines):
            line = lines[index]

            directory_path = _extract_marker(line, "===== DIRECTORY: ", "=====")
            if directory_path is not None:
                entries.append(DirectoryEntry("directory", PurePosixPath(directory_path)))
                index += 1
                continue

            skipped_entry = self._parse_skipped_line(line)
            if skipped_entry is not None:
                entries.append(skipped_entry)
                index += 1
                continue

            file_path = _extract_marker(line, "----- FILE: ", "-----")
            if file_path is not None:
                entry, index = self._parse_file_entry(lines, index, file_path)
                entries.append(entry)
                continue

            if line.startswith("----- FILE"):
                raise SnapshotParseError(f"Malformed plain file marker: {line.strip()}")

            index += 1

        return SnapshotDocument(
            project_name=project_name,
            format_name=self.format_name,
            entries=tuple(entries),
        )

    def _parse_project_name(self, lines: list[str]) -> str | None:
        if not lines:
            return None
        first_line = lines[0].rstrip("\r\n")
        if first_line.startswith("# Project snapshot:"):
            return first_line.removeprefix("# Project snapshot:").strip() or None
        return None

    def _parse_skipped_line(self, line: str) -> SkippedEntry | None:
        match = _SKIPPED_PATTERN.match(line.strip())
        if not match:
            return None
        return SkippedEntry(
            "skipped",
            PurePosixPath(match.group("path").strip()),
            match.group("reason").strip().lower(),
        )

    def _parse_file_entry(
        self,
        lines: list[str],
        start_index: int,
        file_path: str,
    ) -> tuple[FileEntry, int]:
        metadata = FileMetadata()
        content_lines: list[str] = []
        index = start_index + 1

        if index < len(lines) and lines[index].startswith("Size: "):
            metadata = self._parse_metadata_line(lines[index])
            index += 1
            if index >= len(lines):
                raise SnapshotParseError(f"Missing blank line after metadata for {file_path}.")
            if lines[index].strip():
                raise SnapshotParseError(f"Expected blank line after metadata for {file_path}.")
            index += 1

        while index < len(lines):
            end_file_path = _extract_marker(lines[index], "----- END FILE: ", "-----")
            if end_file_path is not None:
                if end_file_path != file_path:
                    raise SnapshotParseError(
                        f"Mismatched plain file end marker for {file_path}: {end_file_path}"
                    )
                return (
                    FileEntry(
                        "file",
                        PurePosixPath(file_path),
                        "".join(content_lines),
                        metadata,
                    ),
                    index + 1,
                )

            if lines[index].startswith("----- END FILE"):
                raise SnapshotParseError(f"Malformed plain file end marker: {lines[index].strip()}")

            content_lines.append(lines[index])
            index += 1

        raise SnapshotParseError(f"File block has no end marker: {file_path}")

    def _parse_metadata_line(self, line: str) -> FileMetadata:
        match = _PLAIN_METADATA_PATTERN.match(line.rstrip("\r\n"))
        if not match:
            raise SnapshotParseError(f"Malformed plain metadata line: {line.strip()}")

        try:
            size = int(match.group("size"))
            mtime = float(match.group("mtime").strip())
        except ValueError as error:
            raise SnapshotParseError(f"Malformed plain metadata line: {line.strip()}") from error

        raw_sha256 = match.group("sha256").strip()
        sha256 = raw_sha256.lower() if _SHA256_PATTERN.match(raw_sha256) else None
        return FileMetadata(size=size, mtime=mtime, sha256=sha256)


class JsonSnapshotParser:
    format_name = "json"

    def parse(self, snapshot_file: Path) -> SnapshotDocument:
        try:
            with snapshot_file.open("r", encoding="utf-8") as file:
                document = json.load(file)
        except json.JSONDecodeError as error:
            raise SnapshotParseError(f"Malformed JSON snapshot: {error.msg}") from error
        except OSError as error:
            raise SnapshotParseError(f"Could not read snapshot file: {snapshot_file}") from error

        if not isinstance(document, dict):
            raise SnapshotParseError("JSON snapshot root must be an object.")

        schema_version = document.get("schema_version", 0)
        _validate_schema_version(schema_version, "JSON snapshot")

        entries_value = document.get("entries")
        if not isinstance(entries_value, list):
            raise SnapshotParseError("JSON snapshot must contain an 'entries' list.")

        project_name = document.get("project")
        if project_name is not None and not isinstance(project_name, str):
            raise SnapshotParseError("JSON snapshot 'project' must be a string when present.")

        entries = tuple(self._parse_entry(entry, index) for index, entry in enumerate(entries_value))
        return SnapshotDocument(project_name, self.format_name, entries)

    def _parse_entry(self, entry: Any, index: int) -> SnapshotEntry:
        if not isinstance(entry, dict):
            raise SnapshotParseError(f"JSON entry {index} must be an object.")

        entry_type = _require_string(entry, "type", f"JSON entry {index}")
        if entry_type == "file":
            return FileEntry(
                "file",
                PurePosixPath(_require_string(entry, "path", f"JSON file entry {index}")),
                _require_string(entry, "content", f"JSON file entry {index}"),
                _parse_metadata(entry.get("metadata"), f"JSON file entry {index}"),
            )
        if entry_type == "directory":
            return DirectoryEntry(
                "directory",
                PurePosixPath(_require_string(entry, "path", f"JSON directory entry {index}")),
            )
        if entry_type == "skipped":
            return SkippedEntry(
                "skipped",
                PurePosixPath(_require_string(entry, "path", f"JSON skipped entry {index}")),
                _require_string(entry, "reason", f"JSON skipped entry {index}"),
            )
        if entry_type == "error":
            message = entry.get("message", entry.get("error"))
            if not isinstance(message, str):
                raise SnapshotParseError(
                    f"JSON error entry {index} requires a string 'message' or 'error'."
                )
            return ErrorEntry(
                "error",
                PurePosixPath(_require_string(entry, "path", f"JSON error entry {index}")),
                message,
            )

        raise SnapshotParseError(f"Unknown JSON entry type at index {index}: {entry_type}")


class XmlSnapshotParser:
    format_name = "xml"

    def parse(self, snapshot_file: Path) -> SnapshotDocument:
        try:
            root = ET.parse(snapshot_file).getroot()
        except ET.ParseError as error:
            raise SnapshotParseError(f"Malformed XML snapshot: {error}") from error
        except OSError as error:
            raise SnapshotParseError(f"Could not read snapshot file: {snapshot_file}") from error

        if root.tag != "project":
            raise SnapshotParseError("XML snapshot root element must be <project>.")

        schema_version = root.attrib.get("schema_version", "0")
        _validate_schema_version(schema_version, "XML snapshot")

        entries: list[SnapshotEntry] = []
        for index, element in enumerate(root):
            entries.append(self._parse_element(element, index))

        return SnapshotDocument(
            project_name=root.attrib.get("name"),
            format_name=self.format_name,
            entries=tuple(entries),
        )

    def _parse_element(self, element: ET.Element, index: int) -> SnapshotEntry:
        if element.tag == "directory":
            return DirectoryEntry(
                "directory",
                PurePosixPath(_require_xml_attribute(element, "path", index)),
            )
        if element.tag == "file":
            if list(element):
                raise SnapshotParseError(f"XML file entry {index} must not contain child elements.")
            return FileEntry(
                "file",
                PurePosixPath(_require_xml_attribute(element, "path", index)),
                element.text or "",
                _parse_xml_metadata(element, index),
            )
        if element.tag == "skipped":
            return SkippedEntry(
                "skipped",
                PurePosixPath(_require_xml_attribute(element, "path", index)),
                _require_xml_attribute(element, "reason", index),
            )
        if element.tag == "error":
            if list(element):
                raise SnapshotParseError(f"XML error entry {index} must not contain child elements.")
            return ErrorEntry(
                "error",
                PurePosixPath(_require_xml_attribute(element, "path", index)),
                element.text or "",
            )

        raise SnapshotParseError(f"Unknown XML entry element at index {index}: <{element.tag}>.")


PARSERS = {
    "plain": PlainSnapshotParser,
    "json": JsonSnapshotParser,
    "xml": XmlSnapshotParser,
}


def _extract_marker(line: str, prefix: str, suffix: str) -> str | None:
    stripped_line = line.strip()
    if not stripped_line.startswith(prefix) or not stripped_line.endswith(suffix):
        return None
    value = stripped_line[len(prefix) : -len(suffix)].strip()
    if not value:
        raise SnapshotParseError(f"Empty path in marker: {stripped_line}")
    return value


def _validate_schema_version(value: Any, context: str) -> None:
    try:
        version = int(value)
    except (TypeError, ValueError) as error:
        raise SnapshotParseError(f"{context} schema_version must be an integer.") from error
    if version > SUPPORTED_SCHEMA_VERSION:
        raise SnapshotParseError(
            f"{context} schema_version {version} is newer than supported version "
            f"{SUPPORTED_SCHEMA_VERSION}."
        )


def _require_string(entry: dict[str, Any], field: str, context: str) -> str:
    value = entry.get(field)
    if not isinstance(value, str):
        raise SnapshotParseError(f"{context} requires a string '{field}'.")
    return value


def _parse_metadata(value: Any, context: str) -> FileMetadata:
    if value is None:
        return FileMetadata()
    if not isinstance(value, dict):
        raise SnapshotParseError(f"{context} metadata must be an object when present.")

    return FileMetadata(
        size=_parse_optional_int(value.get("size"), f"{context} metadata.size"),
        mtime=_parse_optional_float(value.get("mtime"), f"{context} metadata.mtime"),
        sha256=_parse_optional_sha256(value.get("sha256"), f"{context} metadata.sha256"),
    )


def _parse_optional_int(value: Any, context: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise SnapshotParseError(f"{context} must be an integer when present.")
    return value


def _parse_optional_float(value: Any, context: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SnapshotParseError(f"{context} must be numeric when present.")
    return float(value)


def _parse_optional_sha256(value: Any, context: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not _SHA256_PATTERN.match(value):
        raise SnapshotParseError(f"{context} must be a 64-character hexadecimal string.")
    return value.lower()


def _require_xml_attribute(element: ET.Element, name: str, index: int) -> str:
    value = element.attrib.get(name)
    if value is None:
        raise SnapshotParseError(f"XML entry {index} <{element.tag}> requires '{name}'.")
    return value


def _parse_xml_metadata(element: ET.Element, index: int) -> FileMetadata:
    context = f"XML file entry {index}"
    return FileMetadata(
        size=_parse_optional_xml_int(element.attrib.get("size"), f"{context} size"),
        mtime=_parse_optional_xml_float(element.attrib.get("mtime"), f"{context} mtime"),
        sha256=_parse_optional_sha256(element.attrib.get("sha256"), f"{context} sha256"),
    )


def _parse_optional_xml_int(value: str | None, context: str) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError as error:
        raise SnapshotParseError(f"{context} must be an integer when present.") from error


def _parse_optional_xml_float(value: str | None, context: str) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except ValueError as error:
        raise SnapshotParseError(f"{context} must be numeric when present.") from error
