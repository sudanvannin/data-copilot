"""Check whether project-managed runtime data respects the local storage budget."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Final

DEFAULT_MAX_STORAGE_BYTES: Final[int] = 20_000_000_000
MANAGED_DIRECTORY_NAMES: Final[tuple[str, ...]] = ("data", ".runtime")


def calculate_directory_size_bytes(directory_path: Path) -> int:
    """Calculate the size of regular files without following symbolic links."""
    if not directory_path.exists():
        return 0

    total_size_bytes = 0
    pending_directory_paths = [directory_path]

    while pending_directory_paths:
        current_directory_path = pending_directory_paths.pop()
        with os.scandir(current_directory_path) as directory_entries:
            for directory_entry in directory_entries:
                if directory_entry.is_symlink():
                    continue
                if directory_entry.is_dir(follow_symlinks=False):
                    pending_directory_paths.append(Path(directory_entry.path))
                    continue
                if directory_entry.is_file(follow_symlinks=False):
                    total_size_bytes += directory_entry.stat(follow_symlinks=False).st_size

    return total_size_bytes


def read_max_storage_bytes() -> int:
    """Read the storage budget from the environment."""
    raw_max_storage_bytes = os.getenv(
        "DATA_COPILOT_MAX_STORAGE_BYTES",
        str(DEFAULT_MAX_STORAGE_BYTES),
    )
    max_storage_bytes = int(raw_max_storage_bytes)
    if max_storage_bytes <= 0:
        raise ValueError("DATA_COPILOT_MAX_STORAGE_BYTES must be greater than zero.")

    return max_storage_bytes


def main() -> int:
    """Return a failing exit code when managed data exceeds the configured budget."""
    project_root = Path(__file__).resolve().parents[1]
    max_storage_bytes = read_max_storage_bytes()
    used_storage_bytes = sum(
        calculate_directory_size_bytes(project_root / directory_name)
        for directory_name in MANAGED_DIRECTORY_NAMES
    )

    print(f"managed_storage_bytes={used_storage_bytes} max_storage_bytes={max_storage_bytes}")

    if used_storage_bytes > max_storage_bytes:
        print("Storage budget exceeded.")
        return 1

    print("Storage budget respected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
