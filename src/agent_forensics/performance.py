from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class SnapshotStats:
    files: int = 0
    directories: int = 0
    bytes_total: int = 0
    bytes_written: int = 0
    blobs_reused: int = 0

    @property
    def deduplicated_bytes(self) -> int:
        return max(0, self.bytes_total - self.bytes_written)

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "deduplicated_bytes": self.deduplicated_bytes}


def create_cas_snapshot(source: str | Path, cache_root: str | Path, index_path: str | Path) -> SnapshotStats:
    """Create a content-addressed incremental snapshot.

    File bytes are stored once by SHA-256 under ``cache_root/objects``. The trace
    only keeps a small index, so repeated recordings of the same repository reuse
    existing blobs. Symlinks are recorded as links and never followed.
    """
    source_path = Path(source).resolve()
    cache = Path(cache_root).resolve()
    objects = cache / "objects"
    objects.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []
    stats = SnapshotStats()

    for path in sorted(source_path.rglob("*")):
        relative = path.relative_to(source_path).as_posix()
        try:
            info = path.lstat()
        except OSError:
            continue
        mode = stat.S_IMODE(info.st_mode)
        if path.is_symlink():
            entries.append({"path": relative, "type": "symlink", "target": os.readlink(path), "mode": mode})
            continue
        if path.is_dir():
            stats.directories += 1
            entries.append({"path": relative, "type": "directory", "mode": mode})
            continue
        if not path.is_file():
            continue
        digest = _sha256_file(path)
        blob = objects / digest[:2] / digest
        size = info.st_size
        stats.files += 1
        stats.bytes_total += size
        if blob.exists():
            stats.blobs_reused += 1
        else:
            blob.parent.mkdir(parents=True, exist_ok=True)
            temp = blob.with_suffix(".tmp")
            shutil.copyfile(path, temp)
            os.replace(temp, blob)
            stats.bytes_written += size
        entries.append({"path": relative, "type": "file", "sha256": digest, "size": size, "mode": mode})

    value = {"version": 1, "source": str(source_path), "cache_root": str(cache), "entries": entries, "stats": stats.to_dict()}
    output = Path(index_path).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(value, indent=2, sort_keys=True), encoding="utf-8")
    return stats


def restore_cas_snapshot(index_path: str | Path, destination: str | Path, *, cache_root: str | Path | None = None) -> Path:
    index = json.loads(Path(index_path).read_text(encoding="utf-8"))
    if index.get("version") != 1:
        raise ValueError("Unsupported CAS snapshot version")
    cache = Path(cache_root or index["cache_root"]).resolve()
    objects = cache / "objects"
    destination_path = Path(destination).resolve()
    destination_path.mkdir(parents=True, exist_ok=True)
    root = destination_path

    for item in index.get("entries", []):
        relative = Path(str(item["path"]))
        target = (root / relative).resolve()
        if root != target and root not in target.parents:
            raise ValueError(f"Unsafe snapshot path: {relative}")
        kind = item.get("type")
        if kind == "directory":
            target.mkdir(parents=True, exist_ok=True)
        elif kind == "file":
            digest = str(item["sha256"])
            blob = objects / digest[:2] / digest
            if not blob.is_file() or _sha256_file(blob) != digest:
                raise ValueError(f"Missing or corrupt CAS blob: {digest}")
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(blob, target)
            except OSError:
                shutil.copyfile(blob, target)
        elif kind == "symlink":
            target.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(str(item["target"]), target)
        else:
            raise ValueError(f"Unknown snapshot entry type: {kind}")
        if kind != "symlink":
            try:
                target.chmod(int(item.get("mode", 0o644)))
            except OSError:
                pass
    return destination_path


def cache_stats(cache_root: str | Path) -> dict[str, int]:
    objects = Path(cache_root).expanduser().resolve() / "objects"
    files = 0
    total = 0
    if objects.exists():
        for path in objects.rglob("*"):
            if path.is_file():
                files += 1
                total += path.stat().st_size
    return {"objects": files, "bytes": total}


def prune_cache(cache_root: str | Path, *, max_bytes: int | None = None) -> dict[str, int]:
    objects = Path(cache_root).expanduser().resolve() / "objects"
    paths = sorted((p for p in objects.rglob("*") if p.is_file()), key=lambda p: p.stat().st_mtime)
    before = sum(p.stat().st_size for p in paths)
    removed = 0
    removed_bytes = 0
    if max_bytes is not None and before > max_bytes:
        current = before
        for path in paths:
            if current <= max_bytes:
                break
            size = path.stat().st_size
            path.unlink(missing_ok=True)
            removed += 1
            removed_bytes += size
            current -= size
    return {"objects_removed": removed, "bytes_removed": removed_bytes, "bytes_before": before, "bytes_after": before - removed_bytes}


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
