import argparse
import sys
from pathlib import Path

from codeshot.filters import DEFAULT_IGNORES, IgnoreFilter
from codeshot.flattener import flatten_project
from codeshot.formats import FORMATTERS
from codeshot.parsers import PARSERS, SnapshotParseError, UnsupportedSnapshotFormatError
from codeshot.restorer import (
    RestoreIntegrityError,
    RestoreOptions,
    SecurityError,
    restore_project,
)


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    args = list(sys.argv[1:] if argv is None else argv)
    known_commands = {"flatten", "restore"}

    if args and args[0] not in known_commands and not args[0].startswith("-"):
        args.insert(0, "flatten")
    elif not args:
        args.append("--help")

    parser = argparse.ArgumentParser(
        description="A directory-to-text flattener for codebase snapshots."
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    flatten_parser = subparsers.add_parser(
        "flatten",
        help="Flatten a project directory into a single text file.",
    )
    flatten_parser.add_argument(
        "input_directory",
        type=Path,
        help="The project directory to flatten.",
    )
    flatten_parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=Path("project_snapshot.txt"),
        help="The output file path.",
    )
    flatten_parser.add_argument(
        "--format",
        "-f",
        choices=list(FORMATTERS.keys()),
        default="plain",
        help="The output format: plain, markdown, json, or xml.",
    )
    flatten_parser.add_argument(
        "--ignore",
        nargs="*",
        default=list(DEFAULT_IGNORES),
        help="File or directory names to ignore.",
    )
    flatten_parser.add_argument(
        "--max-file-size",
        type=int,
        default=1_000_000,
        help="Maximum file size in bytes. Larger files will be skipped.",
    )

    restore_parser = subparsers.add_parser("restore", help="Restore a project from a snapshot.")
    restore_parser.add_argument(
        "snapshot_file",
        type=Path,
        help=(
            "The snapshot file to restore. Supported restore formats: plain, json, xml. "
            "Markdown is generation-only."
        ),
    )
    restore_parser.add_argument(
        "--output-dir",
        "-o",
        type=Path,
        required=True,
        help="Directory to restore the files into.",
    )
    restore_parser.add_argument(
        "--format",
        "-f",
        choices=["auto", *PARSERS.keys()],
        default="auto",
        help="The restore format. Use auto to detect plain, json, or xml snapshots.",
    )

    return parser.parse_args(args)


def main(argv: list[str] | None = None) -> None:
    args = parse_arguments(argv)

    try:
        if args.command == "flatten":
            formatter_class = FORMATTERS[args.format]
            formatter = formatter_class()
            ignore_filter = IgnoreFilter(args.input_directory.resolve(), args.ignore)

            flatten_project(
                input_dir=args.input_directory,
                output_file=args.output,
                ignore_filter=ignore_filter,
                formatter=formatter,
                max_file_size=args.max_file_size,
            )
            print(f"Successfully flattened {args.input_directory} to {args.output}")
        elif args.command == "restore":
            format_name = None if args.format == "auto" else args.format
            result = restore_project(
                args.snapshot_file,
                args.output_dir,
                RestoreOptions(format_name=format_name),
            )
            print(
                f"Successfully restored {args.snapshot_file} to {args.output_dir}: "
                f"{result.files_written} files written, "
                f"{result.directories_created} directories created."
            )
    except (
        UnsupportedSnapshotFormatError,
        SnapshotParseError,
        SecurityError,
        RestoreIntegrityError,
        FileExistsError,
        FileNotFoundError,
        NotADirectoryError,
        OSError,
    ) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)
    except Exception as error:
        print(f"Unexpected error: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
