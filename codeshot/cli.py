import argparse
import sys
from pathlib import Path
from codeshot.flattener import flatten_project
from codeshot.filters import DEFAULT_IGNORES, IgnoreFilter
from codeshot.formats import FORMATTERS
from codeshot.restorer import restore_project

def parse_arguments() -> argparse.Namespace:
    # If the first argument is not a known command, insert 'flatten' to maintain backward compatibility
    known_commands = {"flatten", "restore"}
    if len(sys.argv) > 1 and sys.argv[1] not in known_commands and not sys.argv[1].startswith("-"):
        sys.argv.insert(1, "flatten")
    elif len(sys.argv) == 1:
        sys.argv.append("--help")

    parser = argparse.ArgumentParser(
        description="A directory-to-text flattener for codebase snapshots."
    )
    
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Flatten command
    flatten_parser = subparsers.add_parser("flatten", help="Flatten a project directory into a single text file.")
    flatten_parser.add_argument("input_directory", type=Path, help="The project directory to flatten.")
    flatten_parser.add_argument("--output", "-o", type=Path, default=Path("project_snapshot.txt"), help="The output file path.")
    flatten_parser.add_argument("--format", "-f", choices=list(FORMATTERS.keys()), default="plain", help="The output format (plain, markdown, json, xml).")
    flatten_parser.add_argument("--ignore", nargs="*", default=list(DEFAULT_IGNORES), help="File or directory names to ignore.")
    flatten_parser.add_argument("--max-file-size", type=int, default=1_000_000, help="Maximum file size in bytes. Larger files will be skipped.")

    # Restore command
    restore_parser = subparsers.add_parser("restore", help="Restore a project from a snapshot.")
    restore_parser.add_argument("snapshot_file", type=Path, help="The plain text snapshot file.")
    restore_parser.add_argument("--output-dir", "-o", type=Path, required=True, help="Directory to restore the files into.")

    return parser.parse_args()

def main() -> None:
    args = parse_arguments()

    if args.command == "flatten":
        formatter_class = FORMATTERS[args.format]
        formatter = formatter_class()
        ignore_filter = IgnoreFilter(args.input_directory.resolve(), args.ignore)

        try:
            flatten_project(
                input_dir=args.input_directory,
                output_file=args.output,
                ignore_filter=ignore_filter,
                formatter=formatter,
                max_file_size=args.max_file_size,
            )
            print(f"Successfully flattened {args.input_directory} to {args.output}")
        except Exception as e:
            print(f"Error: {e}")
            sys.exit(1)
            
    elif args.command == "restore":
        try:
            restore_project(args.snapshot_file, args.output_dir)
            print(f"Successfully restored {args.snapshot_file} to {args.output_dir}")
        except Exception as e:
            print(f"Error: {e}")
            sys.exit(1)

if __name__ == "__main__":
    main()
