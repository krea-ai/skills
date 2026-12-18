"""Shared skill filters and reproducible plugin ZIP writer."""

from __future__ import annotations

import stat
import zipfile
from pathlib import Path


SKIP_DIRS = {
    ".git",
    ".github",
    ".claude-plugin",
    ".codex-plugin",
    ".chatgpt-plugin",
    ".cursor-plugin",
    ".qoder-plugin",
    ".cursor",
    "codex-plugin",
    "node_modules",
    "__pycache__",
    "runs",
    "research",
    "clawhub",
}
SKIP_SUFFIXES = {
    ".pyc",
    ".pdf",
    ".mp4",
    ".mov",
    ".wav",
    ".aiff",
    ".psd",
}


def ignore_skill_entries(directory: str, entries: list[str]) -> set[str]:
    ignored: set[str] = set()
    for entry in entries:
        path = Path(directory) / entry
        if entry in SKIP_DIRS or entry.startswith(".env"):
            ignored.add(entry)
        elif path.suffix.lower() in SKIP_SUFFIXES and path.is_file():
            ignored.add(entry)
    return ignored


def write_zip(staging_root: Path, output_path: Path) -> None:
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(staging_root.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(staging_root).as_posix()
            info = zipfile.ZipInfo(relative)
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = path.stat().st_mode
            permissions = stat.S_IMODE(mode)
            info.external_attr = permissions << 16
            archive.writestr(info, path.read_bytes())
