from __future__ import annotations

import hashlib
import os
import tarfile
from pathlib import Path
from typing import Any, Iterable

DEFAULT_EXCLUDES = {
    ".git",
    ".af",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "build",
}


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_text(value: str) -> str:
    return sha256_bytes(value.encode("utf-8", errors="replace"))


def snapshot_tree(root: str | Path, excludes: Iterable[str] = DEFAULT_EXCLUDES, max_file_bytes: int = 2_000_000) -> dict[str, dict[str, Any]]:
    root_path = Path(root).resolve()
    excluded = set(excludes)
    snapshot: dict[str, dict[str, Any]] = {}
    for current, dirs, files in os.walk(root_path):
        dirs[:] = [d for d in dirs if d not in excluded]
        current_path = Path(current)
        for filename in files:
            path = current_path / filename
            rel = path.relative_to(root_path).as_posix()
            try:
                if path.is_symlink():
                    snapshot[rel] = {"skipped": "symlink"}
                    continue
                stat = path.stat()
                entry: dict[str, Any] = {"size": stat.st_size, "mode": stat.st_mode & 0o777}
                if stat.st_size <= max_file_bytes and path.is_file():
                    entry["sha256"] = sha256_bytes(path.read_bytes())
                else:
                    entry["sha256"] = None
                    entry["omitted"] = True
                snapshot[rel] = entry
            except (OSError, PermissionError):
                snapshot[rel] = {"error": "unreadable"}
    return snapshot


def diff_snapshots(before: dict[str, Any], after: dict[str, Any]) -> dict[str, list[str]]:
    before_keys, after_keys = set(before), set(after)
    return {
        "added": sorted(after_keys - before_keys),
        "removed": sorted(before_keys - after_keys),
        "modified": sorted(k for k in before_keys & after_keys if before[k] != after[k]),
    }


def archive_workspace(root: str | Path, destination: str | Path, excludes: Iterable[str] = DEFAULT_EXCLUDES) -> None:
    root_path = Path(root).resolve()
    destination_path = Path(destination).resolve()
    excluded = set(excludes)
    if destination_path == root_path:
        raise ValueError("Archive destination cannot be the source workspace")
    if root_path in destination_path.parents:
        relative_destination = destination_path.relative_to(root_path)
        if not any(part in excluded for part in relative_destination.parts):
            raise ValueError("Archive destination inside source must be under an excluded directory")

    def filter_member(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
        parts = Path(info.name).parts
        if any(part in excluded for part in parts):
            return None
        if info.issym() or info.islnk() or info.isdev():
            return None
        return info

    destination_path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(destination_path, "w:gz", format=tarfile.PAX_FORMAT) as archive:
        for child in root_path.iterdir():
            if child.name in excluded:
                continue
            archive.add(child, arcname=child.name, filter=filter_member, recursive=True)


def safe_extract(
    archive_path: str | Path,
    destination: str | Path,
    *,
    max_members: int = 200_000,
    max_total_bytes: int = 4_000_000_000,
) -> None:
    """Extract a workspace archive without links, devices or path traversal.

    This intentionally avoids relying on version-specific tar extraction filters so
    the same security boundary works on every supported Python version.
    """
    destination_path = Path(destination).resolve()
    destination_path.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:*") as archive:
        members = archive.getmembers()
        if len(members) > max_members:
            raise ValueError(f"Archive has too many members: {len(members)} > {max_members}")
        total_bytes = sum(max(0, member.size) for member in members if member.isfile())
        if total_bytes > max_total_bytes:
            raise ValueError(f"Archive expands beyond safety limit: {total_bytes} > {max_total_bytes}")
        for member in members:
            if member.issym() or member.islnk() or member.isdev():
                raise ValueError(f"Unsafe archive member type: {member.name}")
            target = (destination_path / member.name).resolve()
            if destination_path not in target.parents and target != destination_path:
                raise ValueError(f"Unsafe archive member: {member.name}")
        for member in members:
            try:
                archive.extract(
                    member,
                    destination_path,
                    set_attrs=True,
                    numeric_owner=False,
                    filter="fully_trusted",
                )
            except TypeError:  # Python versions without extraction filters.
                archive.extract(member, destination_path, set_attrs=True, numeric_owner=False)
