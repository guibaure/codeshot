import json
from pathlib import Path
from typing import IO, Protocol
from xml.sax.saxutils import escape, quoteattr

from codeshot.snapshot import FileMetadata

SCHEMA_VERSION = 1


class Formatter(Protocol):
    def start_project(self, out: IO[str], project_name: str) -> None: ...
    def end_project(self, out: IO[str]) -> None: ...
    def format_directory(self, out: IO[str], relative_path: Path) -> None: ...
    def format_file(
        self,
        out: IO[str],
        relative_path: Path,
        content: str,
        metadata: FileMetadata,
    ) -> None: ...
    def format_skipped(self, out: IO[str], relative_path: Path, reason: str) -> None: ...
    def format_error(self, out: IO[str], relative_path: Path, error_msg: str) -> None: ...


def _snapshot_path(relative_path: Path) -> str:
    return relative_path.as_posix()


def _metadata_dict(metadata: FileMetadata) -> dict[str, int | float | str | None]:
    return {
        "size": metadata.size,
        "mtime": metadata.mtime,
        "sha256": metadata.sha256,
    }


def _xml_attributes(attributes: dict[str, object | None]) -> str:
    return " ".join(
        f"{name}={quoteattr(str(value))}"
        for name, value in attributes.items()
        if value is not None
    )


class PlainFormatter:
    def start_project(self, out: IO[str], project_name: str) -> None:
        out.write(f"# Project snapshot: {project_name}\n\n")

    def end_project(self, out: IO[str]) -> None:
        pass

    def format_directory(self, out: IO[str], relative_path: Path) -> None:
        path = _snapshot_path(relative_path)
        out.write(f"===== DIRECTORY: {path} =====\n\n")

    def format_file(
        self,
        out: IO[str],
        relative_path: Path,
        content: str,
        metadata: FileMetadata,
    ) -> None:
        path = _snapshot_path(relative_path)
        out.write(f"----- FILE: {path} -----\n")
        out.write(
            f"Size: {metadata.size} bytes | "
            f"Mtime: {metadata.mtime} | "
            f"SHA256: {metadata.sha256}\n\n"
        )
        out.write(content)
        if not content.endswith("\n"):
            out.write("\n")
        out.write(f"----- END FILE: {path} -----\n\n")

    def format_skipped(self, out: IO[str], relative_path: Path, reason: str) -> None:
        path = _snapshot_path(relative_path)
        out.write(f"----- SKIPPED {reason.upper()} FILE: {path} -----\n\n")

    def format_error(self, out: IO[str], relative_path: Path, error_msg: str) -> None:
        path = _snapshot_path(relative_path)
        out.write(f"----- FILE: {path} -----\n")
        out.write(f"[{error_msg}]\n")
        out.write(f"----- END FILE: {path} -----\n\n")


class MarkdownFormatter:
    def _get_fence(self, content: str) -> str:
        fence = "```"
        while fence in content:
            fence += "`"
        return fence

    def _get_lang(self, path: Path) -> str:
        ext = path.suffix.lower().strip(".")
        mapping = {
            "py": "python",
            "js": "javascript",
            "ts": "typescript",
            "md": "markdown",
            "json": "json",
            "html": "html",
            "css": "css",
        }
        return mapping.get(ext, ext)

    def start_project(self, out: IO[str], project_name: str) -> None:
        out.write(f"# Project: `{project_name}`\n\n")

    def end_project(self, out: IO[str]) -> None:
        pass

    def format_directory(self, out: IO[str], relative_path: Path) -> None:
        out.write(f"## Directory: `{_snapshot_path(relative_path)}`\n\n")

    def format_file(
        self,
        out: IO[str],
        relative_path: Path,
        content: str,
        metadata: FileMetadata,
    ) -> None:
        out.write(f"### File: `{_snapshot_path(relative_path)}`\n\n")
        out.write(
            f"**Metadata:** Size: {metadata.size} bytes | "
            f"Mtime: {metadata.mtime} | "
            f"SHA256: `{metadata.sha256}`\n\n"
        )
        fence = self._get_fence(content)
        lang = self._get_lang(relative_path)
        out.write(f"{fence}{lang}\n")
        out.write(content)
        if not content.endswith("\n"):
            out.write("\n")
        out.write(f"{fence}\n\n")

    def format_skipped(self, out: IO[str], relative_path: Path, reason: str) -> None:
        out.write(f"### File: `{_snapshot_path(relative_path)}`\n\n")
        out.write(f"> **Skipped:** {reason}\n\n")

    def format_error(self, out: IO[str], relative_path: Path, error_msg: str) -> None:
        out.write(f"### File: `{_snapshot_path(relative_path)}`\n\n")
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
        out.write(f'  "schema_version": {SCHEMA_VERSION},\n')
        out.write(f'  "project": {json.dumps(project_name)},\n')
        out.write('  "entries": [\n')

    def end_project(self, out: IO[str]) -> None:
        out.write("\n  ]\n}\n")

    def format_directory(self, out: IO[str], relative_path: Path) -> None:
        self._write_comma(out)
        entry = {"type": "directory", "path": _snapshot_path(relative_path)}
        out.write("    " + json.dumps(entry))

    def format_file(
        self,
        out: IO[str],
        relative_path: Path,
        content: str,
        metadata: FileMetadata,
    ) -> None:
        self._write_comma(out)
        entry = {
            "type": "file",
            "path": _snapshot_path(relative_path),
            "content": content,
            "metadata": _metadata_dict(metadata),
        }
        out.write("    " + json.dumps(entry))

    def format_skipped(self, out: IO[str], relative_path: Path, reason: str) -> None:
        self._write_comma(out)
        entry = {"type": "skipped", "path": _snapshot_path(relative_path), "reason": reason}
        out.write("    " + json.dumps(entry))

    def format_error(self, out: IO[str], relative_path: Path, error_msg: str) -> None:
        self._write_comma(out)
        entry = {"type": "error", "path": _snapshot_path(relative_path), "message": error_msg}
        out.write("    " + json.dumps(entry))


class XmlFormatter:
    def start_project(self, out: IO[str], project_name: str) -> None:
        attrs = _xml_attributes({"name": project_name, "schema_version": SCHEMA_VERSION})
        out.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        out.write(f"<project {attrs}>\n")

    def end_project(self, out: IO[str]) -> None:
        out.write("</project>\n")

    def format_directory(self, out: IO[str], relative_path: Path) -> None:
        attrs = _xml_attributes({"path": _snapshot_path(relative_path)})
        out.write(f"  <directory {attrs} />\n")

    def format_file(
        self,
        out: IO[str],
        relative_path: Path,
        content: str,
        metadata: FileMetadata,
    ) -> None:
        attrs = _xml_attributes(
            {
                "path": _snapshot_path(relative_path),
                "size": metadata.size,
                "mtime": metadata.mtime,
                "sha256": metadata.sha256,
            }
        )
        out.write(f"  <file {attrs}>{escape(content)}</file>\n")

    def format_skipped(self, out: IO[str], relative_path: Path, reason: str) -> None:
        attrs = _xml_attributes({"path": _snapshot_path(relative_path), "reason": reason})
        out.write(f"  <skipped {attrs} />\n")

    def format_error(self, out: IO[str], relative_path: Path, error_msg: str) -> None:
        attrs = _xml_attributes({"path": _snapshot_path(relative_path)})
        out.write(f"  <error {attrs}>{escape(error_msg)}</error>\n")


FORMATTERS = {
    "plain": PlainFormatter,
    "markdown": MarkdownFormatter,
    "json": JsonFormatter,
    "xml": XmlFormatter,
}
