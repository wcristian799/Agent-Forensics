from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tarfile
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .models import utc_now
from .workspace import DEFAULT_EXCLUDES, archive_workspace, safe_extract, sha256_bytes


@dataclass(slots=True)
class CheckpointInfo:
    mode: str
    source: str
    destination: str
    created_at: str
    git_head: str | None = None
    digest: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def create_checkpoint(root: str | Path, destination: str | Path, *, mode: str = "archive") -> CheckpointInfo:
    root_path = Path(root).resolve()
    destination_path = Path(destination).resolve()
    if not root_path.is_dir():
        raise FileNotFoundError(root_path)
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    normalized = mode.lower()
    if normalized == "archive":
        archive_workspace(root_path, destination_path)
        return CheckpointInfo(
            mode="archive",
            source=str(root_path),
            destination=str(destination_path),
            created_at=utc_now(),
            digest=_file_sha256(destination_path),
        )
    if normalized in {"git", "worktree"}:
        return _create_git_checkpoint(root_path, destination_path)
    if normalized in {"oci", "container"}:
        return _create_oci_checkpoint(root_path, destination_path)
    raise ValueError("checkpoint mode must be archive, git or oci")


def restore_checkpoint(checkpoint: str | Path, destination: str | Path, *, mode: str | None = None) -> CheckpointInfo:
    checkpoint_path = Path(checkpoint).resolve()
    destination_path = Path(destination).resolve()
    if not checkpoint_path.exists():
        raise FileNotFoundError(checkpoint_path)
    detected = mode or detect_checkpoint_mode(checkpoint_path)
    if detected == "archive":
        safe_extract(checkpoint_path, destination_path)
        return CheckpointInfo("archive", str(checkpoint_path), str(destination_path), utc_now(), digest=_file_sha256(checkpoint_path))
    if detected == "git":
        with tempfile.TemporaryDirectory(prefix="af-git-restore-") as temp:
            temp_path = Path(temp)
            safe_extract(checkpoint_path, temp_path)
            metadata = json.loads((temp_path / "metadata.json").read_text(encoding="utf-8"))
            safe_extract(temp_path / "workspace.tar.gz", destination_path)
        return CheckpointInfo("git", str(checkpoint_path), str(destination_path), utc_now(), git_head=metadata.get("git_head"), digest=_file_sha256(checkpoint_path))
    if detected == "oci":
        return _restore_oci_checkpoint(checkpoint_path, destination_path)
    raise ValueError(f"Unknown checkpoint mode: {detected}")


def detect_checkpoint_mode(path: str | Path) -> str:
    checkpoint = Path(path)
    with tarfile.open(checkpoint, "r:*") as archive:
        names = set(archive.getnames())
    if "oci-layout" in names or "index.json" in names:
        return "oci"
    if "metadata.json" in names and "workspace.tar.gz" in names:
        return "git"
    return "archive"


def _create_git_checkpoint(root: Path, destination: Path) -> CheckpointInfo:
    if not _is_git_repository(root):
        raise ValueError(f"Not a Git working tree: {root}")
    head = _git(root, ["rev-parse", "HEAD"]).strip()
    with tempfile.TemporaryDirectory(prefix="af-git-checkpoint-") as temp:
        stage = Path(temp)
        workspace_archive = stage / "workspace.tar.gz"
        archive_workspace(root, workspace_archive)
        metadata = {
            "schema": "agent-forensics.git-checkpoint/v1",
            "created_at": utc_now(),
            "source": str(root),
            "git_head": head,
            "branch": _git(root, ["branch", "--show-current"]).strip(),
            "status": _git(root, ["status", "--porcelain=v1"]),
        }
        (stage / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
        diff = _git(root, ["diff", "--binary", "HEAD"], check=False)
        (stage / "working-tree.patch").write_text(diff, encoding="utf-8")
        bundle_path = stage / "repository.bundle"
        completed = subprocess.run(
            ["git", "bundle", "create", str(bundle_path), "--all"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            # A repository with no named refs can still be restored from the
            # workspace archive; record the failure instead of aborting.
            metadata["bundle_error"] = completed.stderr.strip()
            (stage / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
        with tarfile.open(destination, "w:gz") as outer:
            for child in sorted(stage.iterdir()):
                outer.add(child, arcname=child.name)
    return CheckpointInfo("git", str(root), str(destination), utc_now(), git_head=head, digest=_file_sha256(destination))


def _create_oci_checkpoint(root: Path, destination: Path) -> CheckpointInfo:
    with tempfile.TemporaryDirectory(prefix="af-oci-checkpoint-") as temp:
        layout = Path(temp)
        blobs = layout / "blobs" / "sha256"
        blobs.mkdir(parents=True)
        (layout / "oci-layout").write_text(json.dumps({"imageLayoutVersion": "1.0.0"}), encoding="utf-8")

        layer_tmp = layout / "workspace-layer.tar"
        with tarfile.open(layer_tmp, "w", format=tarfile.PAX_FORMAT) as layer_archive:
            def filter_member(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
                if any(part in DEFAULT_EXCLUDES for part in Path(info.name).parts):
                    return None
                if info.issym() or info.islnk() or info.isdev():
                    return None
                return info
            for child in root.iterdir():
                if child.name in DEFAULT_EXCLUDES:
                    continue
                layer_archive.add(child, arcname=child.name, filter=filter_member, recursive=True)
        layer_bytes = layer_tmp.read_bytes()
        layer_digest = sha256_bytes(layer_bytes)
        layer_blob = blobs / layer_digest
        layer_tmp.replace(layer_blob)

        config = {
            "created": utc_now(),
            "architecture": "unknown",
            "os": "unknown",
            "config": {"Labels": {"org.agent-forensics.checkpoint": "workspace"}},
            "rootfs": {"type": "layers", "diff_ids": [f"sha256:{layer_digest}"]},
            "history": [{"created": utc_now(), "created_by": "agent-forensics checkpoint"}],
        }
        config_bytes = json.dumps(config, separators=(",", ":"), sort_keys=True).encode("utf-8")
        config_digest = sha256_bytes(config_bytes)
        (blobs / config_digest).write_bytes(config_bytes)

        manifest = {
            "schemaVersion": 2,
            "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "config": {
                "mediaType": "application/vnd.oci.image.config.v1+json",
                "digest": f"sha256:{config_digest}",
                "size": len(config_bytes),
            },
            "layers": [
                {
                    "mediaType": "application/vnd.oci.image.layer.v1.tar",
                    "digest": f"sha256:{layer_digest}",
                    "size": len(layer_bytes),
                    "annotations": {"org.opencontainers.image.title": "workspace-before.tar"},
                }
            ],
            "annotations": {
                "org.opencontainers.image.title": "Agent Forensics workspace checkpoint",
                "org.opencontainers.image.created": utc_now(),
            },
        }
        manifest_bytes = json.dumps(manifest, separators=(",", ":"), sort_keys=True).encode("utf-8")
        manifest_digest = sha256_bytes(manifest_bytes)
        (blobs / manifest_digest).write_bytes(manifest_bytes)
        index = {
            "schemaVersion": 2,
            "mediaType": "application/vnd.oci.image.index.v1+json",
            "manifests": [
                {
                    "mediaType": "application/vnd.oci.image.manifest.v1+json",
                    "digest": f"sha256:{manifest_digest}",
                    "size": len(manifest_bytes),
                    "annotations": {"org.opencontainers.image.ref.name": "agent-forensics-checkpoint"},
                }
            ],
        }
        (layout / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
        with tarfile.open(destination, "w:gz") as outer:
            for child in sorted(layout.iterdir()):
                outer.add(child, arcname=child.name)
    return CheckpointInfo("oci", str(root), str(destination), utc_now(), digest=_file_sha256(destination))


def _restore_oci_checkpoint(checkpoint: Path, destination: Path) -> CheckpointInfo:
    with tempfile.TemporaryDirectory(prefix="af-oci-restore-") as temp:
        layout = Path(temp)
        safe_extract(checkpoint, layout)
        index = json.loads((layout / "index.json").read_text(encoding="utf-8"))
        descriptor = index["manifests"][0]
        manifest_digest = descriptor["digest"].split(":", 1)[1]
        manifest_path = layout / "blobs" / "sha256" / manifest_digest
        manifest_bytes = manifest_path.read_bytes()
        if sha256_bytes(manifest_bytes) != manifest_digest:
            raise ValueError("OCI manifest digest mismatch")
        manifest = json.loads(manifest_bytes)
        layer_digest = manifest["layers"][0]["digest"].split(":", 1)[1]
        layer_path = layout / "blobs" / "sha256" / layer_digest
        layer_bytes = layer_path.read_bytes()
        if sha256_bytes(layer_bytes) != layer_digest:
            raise ValueError("OCI layer digest mismatch")
        safe_extract(layer_path, destination)
    return CheckpointInfo("oci", str(checkpoint), str(destination), utc_now(), digest=_file_sha256(checkpoint))


def _is_git_repository(root: Path) -> bool:
    completed = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=root, capture_output=True, text=True, check=False)
    return completed.returncode == 0 and completed.stdout.strip() == "true"


def _git(root: Path, args: list[str], *, check: bool = True) -> str:
    completed = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    if check and completed.returncode != 0:
        raise ValueError(completed.stderr.strip() or f"git {' '.join(args)} failed")
    return completed.stdout


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
