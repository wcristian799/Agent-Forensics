from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .models import utc_now

INTEGRITY_FILE = "integrity.json"
INTEGRITY_SCHEMA = "agent-forensics.integrity/v1"


@dataclass(slots=True)
class IntegrityEntry:
    sha256: str
    size: int


@dataclass(slots=True)
class IntegrityReport:
    valid: bool
    checked: int
    missing: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    untracked: list[str] = field(default_factory=list)
    malformed: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def sha256_file(path: str | Path, *, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def build_integrity_manifest(root: str | Path) -> dict[str, Any]:
    root_path = Path(root).resolve()
    if not root_path.is_dir():
        raise FileNotFoundError(root_path)
    files: dict[str, dict[str, Any]] = {}
    for path in sorted(root_path.rglob("*")):
        if not path.is_file() or path.name == INTEGRITY_FILE:
            continue
        rel = path.relative_to(root_path).as_posix()
        files[rel] = {"sha256": sha256_file(path), "size": path.stat().st_size}
    return {"schema": INTEGRITY_SCHEMA, "generated_at": utc_now(), "files": files}


def write_integrity_manifest(root: str | Path) -> Path:
    root_path = Path(root).resolve()
    target = root_path / INTEGRITY_FILE
    value = build_integrity_manifest(root_path)
    temp = target.with_suffix(".json.tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, ensure_ascii=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temp.replace(target)
    return target


def verify_integrity(root: str | Path, *, allow_untracked: bool = True) -> IntegrityReport:
    root_path = Path(root).resolve()
    manifest_path = root_path / INTEGRITY_FILE
    if not manifest_path.is_file():
        return IntegrityReport(valid=False, checked=0, malformed=[f"missing {INTEGRITY_FILE}"])
    try:
        value = json.loads(manifest_path.read_text(encoding="utf-8"))
        files = value["files"]
        if value.get("schema") != INTEGRITY_SCHEMA or not isinstance(files, dict):
            raise ValueError("unsupported integrity manifest")
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        return IntegrityReport(valid=False, checked=0, malformed=[str(exc)])

    missing: list[str] = []
    modified: list[str] = []
    malformed: list[str] = []
    for rel, expected in files.items():
        if not isinstance(rel, str) or not isinstance(expected, dict):
            malformed.append(str(rel))
            continue
        path = (root_path / rel).resolve()
        if root_path not in path.parents:
            malformed.append(rel)
            continue
        if not path.is_file():
            missing.append(rel)
            continue
        expected_hash = expected.get("sha256")
        expected_size = expected.get("size")
        if path.stat().st_size != expected_size or sha256_file(path) != expected_hash:
            modified.append(rel)

    tracked = set(files)
    actual = {
        path.relative_to(root_path).as_posix()
        for path in root_path.rglob("*")
        if path.is_file() and path.name != INTEGRITY_FILE
    }
    untracked = sorted(actual - tracked)
    valid = not (missing or modified or malformed or (untracked and not allow_untracked))
    return IntegrityReport(
        valid=valid,
        checked=len(files),
        missing=sorted(missing),
        modified=sorted(modified),
        untracked=untracked,
        malformed=sorted(malformed),
    )
