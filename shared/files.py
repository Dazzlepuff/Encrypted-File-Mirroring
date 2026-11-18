"""Filename filtering and atomic writes for the watched and mirrored folders."""

import os
import tempfile
from pathlib import Path

from shared.protocol import is_safe_filename


TEMP_SUFFIXES = {".bak", ".crdownload", ".part", ".swp", ".swx", ".temp", ".tmp"}


def is_watchable_filename(name: str) -> bool:
    return is_safe_filename(name) and Path(name).suffix.lower() not in TEMP_SUFFIXES


def atomic_write(destination: Path, contents: bytes) -> None:
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=destination.parent, prefix=".transfer-", suffix=".tmp", delete=False
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(contents)
        os.replace(temporary_path, destination)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
