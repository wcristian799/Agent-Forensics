from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Mapping, Sequence
from uuid import uuid4

from .checkpoint import create_checkpoint
from .integrity import write_integrity_manifest
from .models import Event, TraceManifest, utc_now
from .performance import create_cas_snapshot
from .redaction import redact_mapping, redact_text
from .storage import TraceBundle
from .version import __version__
from .workspace import archive_workspace, diff_snapshots, sha256_text, snapshot_tree

_CAPTURE_ENV_KEYS = {
    "CI",
    "LANG",
    "LC_ALL",
    "NODE_ENV",
    "PYTHONPATH",
    "PYTHONUNBUFFERED",
    "TERM",
}


def record_command(
    command: Sequence[str],
    *,
    name: str = "agent-run",
    cwd: str | Path = ".",
    store: str | Path = ".af/traces",
    timeout: float | None = 600,
    env: Mapping[str, str] | None = None,
    diagnosis_config: dict[str, Any] | None = None,
    archive: bool = True,
    checkpoint_mode: str = "archive",
    incremental_snapshot: bool = True,
    snapshot_cache: str | Path | None = None,
) -> TraceBundle:
    if not command:
        raise ValueError("command must not be empty")
    if checkpoint_mode not in {"archive", "git", "worktree", "oci", "container"}:
        raise ValueError("checkpoint_mode must be archive, git or oci")
    cwd_path = Path(cwd).resolve()
    if not cwd_path.is_dir():
        raise FileNotFoundError(f"Working directory does not exist: {cwd_path}")

    trace_id = f"af_{time.strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}"
    captured_env = {key: os.environ[key] for key in _CAPTURE_ENV_KEYS if key in os.environ}
    if env:
        captured_env.update({str(k): str(v) for k, v in env.items()})

    manifest = TraceManifest(
        trace_id=trace_id,
        name=name,
        created_at=utc_now(),
        command=list(command),
        cwd=str(cwd_path),
        metadata={
            "captured_env": redact_mapping(captured_env),
            "diagnosis": diagnosis_config or {},
            "checkpoint_mode": checkpoint_mode,
            "agent_forensics_version": __version__,
            "python_version": platform.python_version(),
            "platform": platform.platform(),
        },
    )
    bundle = TraceBundle.create(store, manifest)
    external_events = bundle.artifact("external-events.jsonl")
    run_env = os.environ.copy()
    run_env.update(captured_env)
    run_env["AF_EVENT_FILE"] = str(external_events)
    run_env["AF_TRACE_ID"] = trace_id
    _ensure_agent_forensics_importable(run_env)

    bundle.append_event(Event("trace.start", name, {"command": list(command), "cwd": str(cwd_path)}))
    before = snapshot_tree(cwd_path)
    bundle.artifact("workspace-before.json").write_text(json.dumps(before, indent=2, sort_keys=True), encoding="utf-8")
    if archive:
        archive_workspace(cwd_path, bundle.artifact("workspace-before.tar.gz"))
        manifest.workspace_archived = True
        if checkpoint_mode in {"git", "worktree"}:
            info = create_checkpoint(cwd_path, bundle.artifact("workspace-before.git.afcp.tar.gz"), mode="git")
            manifest.metadata["checkpoint"] = info.to_dict()
        elif checkpoint_mode in {"oci", "container"}:
            info = create_checkpoint(cwd_path, bundle.artifact("workspace-before.oci.tar.gz"), mode="oci")
            manifest.metadata["checkpoint"] = info.to_dict()
        bundle.save_manifest(manifest)
    if incremental_snapshot:
        cache_root = Path(snapshot_cache).expanduser().resolve() if snapshot_cache else Path(store).expanduser().resolve().parent / "cache" / "workspaces"
        stats = create_cas_snapshot(cwd_path, cache_root, bundle.artifact("workspace-before.cas.json"))
        manifest.metadata["incremental_snapshot"] = {"cache_root": str(cache_root), **stats.to_dict()}
        bundle.save_manifest(manifest)

    start = time.monotonic()
    timed_out = False
    try:
        completed = subprocess.run(
            list(command),
            cwd=cwd_path,
            env=run_env,
            capture_output=True,
            text=True,
            timeout=timeout,
            errors="replace",
            check=False,
        )
        exit_code = completed.returncode
        stdout = completed.stdout
        stderr = completed.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        exit_code = 124
        stdout = _decode_timeout_stream(exc.stdout)
        stderr = _decode_timeout_stream(exc.stderr) + f"\nAgent Forensics timeout after {timeout}s"

    duration_ms = round((time.monotonic() - start) * 1000)
    stdout_redacted = redact_text(stdout)
    stderr_redacted = redact_text(stderr)
    bundle.artifact("stdout.txt").write_text(stdout_redacted, encoding="utf-8")
    bundle.artifact("stderr.txt").write_text(stderr_redacted, encoding="utf-8")

    _ingest_external_events(bundle, external_events)
    after = snapshot_tree(cwd_path)
    bundle.artifact("workspace-after.json").write_text(json.dumps(after, indent=2, sort_keys=True), encoding="utf-8")
    changes = diff_snapshots(before, after)
    bundle.artifact("workspace-diff.json").write_text(json.dumps(changes, indent=2, sort_keys=True), encoding="utf-8")
    git_patch = _git_diff(cwd_path)
    if git_patch:
        bundle.artifact("git.diff").write_text(redact_text(git_patch), encoding="utf-8")

    bundle.append_event(
        Event(
            "command.result",
            Path(command[0]).name,
            {
                "exit_code": exit_code,
                "duration_ms": duration_ms,
                "timed_out": timed_out,
                "stdout_sha256": sha256_text(stdout_redacted),
                "stderr_sha256": sha256_text(stderr_redacted),
                "workspace_changes": changes,
            },
        )
    )
    manifest.status = "passed" if exit_code == 0 else "failed"
    manifest.exit_code = exit_code
    manifest.duration_ms = duration_ms
    manifest.stdout_sha256 = sha256_text(stdout_redacted)
    manifest.stderr_sha256 = sha256_text(stderr_redacted)
    bundle.save_manifest(manifest)
    write_integrity_manifest(bundle.path)
    return bundle


def _decode_timeout_stream(value: bytes | str | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _ingest_external_events(bundle: TraceBundle, path: Path) -> None:
    if not path.exists():
        return
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
                raw["seq"] = 0
                if isinstance(raw.get("payload"), dict):
                    raw["payload"] = redact_mapping(raw["payload"])
                bundle.append_event(Event.from_dict(raw))
            except (json.JSONDecodeError, TypeError, ValueError) as exc:
                bundle.append_event(Event("instrumentation.error", "invalid-external-event", {"error": str(exc)}))


def _git_diff(cwd: Path) -> str:
    try:
        probe = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=cwd, capture_output=True, text=True, timeout=5)
        if probe.returncode != 0:
            return ""
        diff = subprocess.run(["git", "diff", "--binary", "--no-ext-diff"], cwd=cwd, capture_output=True, text=True, timeout=15)
        return diff.stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _ensure_agent_forensics_importable(env: dict[str, str]) -> None:
    """Make SDK instrumentation importable in source checkouts and editable installs."""
    package_parent = str(Path(__file__).resolve().parents[1])
    current = env.get("PYTHONPATH", "")
    parts: list[str] = []
    for value in current.split(os.pathsep):
        if not value:
            continue
        path = Path(value)
        parts.append(str(path.resolve()) if not path.is_absolute() else str(path))
    if package_parent not in parts:
        parts.insert(0, package_parent)
    env["PYTHONPATH"] = os.pathsep.join(parts)
