from pathlib import Path

def is_safe_path(base_dir: Path, target_path: Path) -> bool:
    """
    Ensure the target_path resolves strictly within the base_dir to prevent path traversal attacks.
    """
    try:
        resolved_target = target_path.resolve()
        resolved_base = base_dir.resolve()
        return resolved_base in resolved_target.parents or resolved_target == resolved_base
    except Exception:
        return False

def restore_project(snapshot_file: Path, output_dir: Path) -> None:
    """
    Restore a project directory from a plain text snapshot.
    """
    snapshot_file = snapshot_file.resolve()
    output_dir = output_dir.resolve()

    if not snapshot_file.exists() or not snapshot_file.is_file():
        raise FileNotFoundError(f"Snapshot file not found: {snapshot_file}")

    output_dir.mkdir(parents=True, exist_ok=True)

    with snapshot_file.open("r", encoding="utf-8") as f:
        first_line = f.readline()
        if first_line.strip().startswith("{") or first_line.strip().startswith("<?xml") or first_line.startswith("# Project:"):
            raise ValueError(f"Restorer currently only supports 'plain' format snapshots. Unsupported format detected in {snapshot_file.name}")
        f.seek(0)

        in_file = False
        current_file_path: Path | None = None
        current_content: list[str] = []
        skip_lines = 0

        for line in f:
            if not in_file:
                if line.startswith("----- FILE: ") and line.strip().endswith("-----"):
                    rel_path_str = line[len("----- FILE: "):-len("-----\n")].strip()
                    current_file_path = output_dir / rel_path_str
                    
                    if not is_safe_path(output_dir, current_file_path):
                        raise SecurityError(f"Path traversal detected: {rel_path_str}")
                        
                    in_file = True
                    current_content = []
                    skip_lines = 2 # Skip metadata line and the following blank line
            else:
                if skip_lines > 0:
                    skip_lines -= 1
                    continue
                    
                if line.startswith("----- END FILE: ") and line.strip().endswith("-----"):
                    # End of file reached, write it
                    if current_file_path:
                        current_file_path.parent.mkdir(parents=True, exist_ok=True)
                        content_to_write = "".join(current_content)
                        # Remove the trailing newline added by the formatter if any, but since we read lines
                        # we have the exact content except perhaps an extra trailing newline added by format_file.
                        # Wait, the formatter does: out.write(content); if not ends with \n: out.write(\n).
                        # And we read line by line. So current_content has the exact text, possibly with one extra \n
                        # if the original didn't have it. We will just write it as is for now.
                        current_file_path.write_text(content_to_write, encoding="utf-8")
                    
                    in_file = False
                    current_file_path = None
                    current_content = []
                else:
                    current_content.append(line)

class SecurityError(Exception):
    pass
