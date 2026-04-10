import argparse
from pathlib import Path
from codeshot.flattener import flatten_project
from codeshot.filters import DEFAULT_IGNORES, IgnoreFilter
from codeshot.formats import FORMATTERS

def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Flatten a project directory into a single text file."
    )

    parser.add_argument(
        "input_directory",
        type=Path,
        help="The project directory to flatten.",
    )

    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=Path("project_snapshot.txt"),
        help="The output file path.",
    )

    parser.add_argument(
        "--format",
        "-f",
        choices=list(FORMATTERS.keys()),
        default="plain",
        help="The output format (plain, markdown, json).",
    )

    parser.add_argument(
        "--ignore",
        nargs="*",
        default=list(DEFAULT_IGNORES),
        help="File or directory names to ignore.",
    )

    parser.add_argument(
        "--max-file-size",
        type=int,
        default=1_000_000,
        help="Maximum file size in bytes. Larger files will be skipped.",
    )

    return parser.parse_args()

def main() -> None:
    args = parse_arguments()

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
        exit(1)

if __name__ == "__main__":
    main()
