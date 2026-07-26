from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Mapping

from .checkpoint import restore_checkpoint
from .storage import TraceBundle
from .performance import restore_cas_snapshot
from .sandbox import ensure_agent_forensics_pythonpath, run_sandboxed
from .workspace import safe_extract, sha256_text


@dataclass(slots=True)
class ReplayResult:
    trace_id: str
    exit_code: int
    duration_ms: int
    stdout: str
    stderr: str
    stdout_matches: bool
    exit_code_matches: bool
    workspace: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def replay_trace(
    trace: str | Path,
    *,
    timeout: float | None = 600,
    env: Mapping[str, str] | None = None,
    keep_workspace: bool = False,
    sandbox: str = "local",
    docker_image: str = "python:3.13-slim",
    docker_network: str = "none",
) -> ReplayResult:
    bundle = TraceBundle(trace)
    manifest = bundle.load_manifest()
    archive = bundle.artifact("workspace-before.tar.gz")
    git_checkpoint = bundle.artifact("workspace-before.git.afcp.tar.gz")
    oci_checkpoint = bundle.artifact("workspace-before.oci.tar.gz")
    cas_index = bundle.artifact("workspace-before.cas.json")
    if not archive.exists() and not git_checkpoint.exists() and not oci_checkpoint.exists() and not cas_index.exists():
        raise FileNotFoundError("Trace does not contain a workspace checkpoint; record with workspace archiving enabled")

    temp_root = Path(tempfile.mkdtemp(prefix=f"{manifest.trace_id}-replay-"))
    if archive.exists():
        safe_extract(archive, temp_root)
    elif git_checkpoint.exists():
        restore_checkpoint(git_checkpoint, temp_root, mode="git")
    elif oci_checkpoint.exists():
        restore_checkpoint(oci_checkpoint, temp_root, mode="oci")
    else:
        restore_cas_snapshot(cas_index, temp_root)
    run_env = os.environ.copy()
    captured = manifest.metadata.get("captured_env", {})
    run_env.update({k: v for k, v in captured.items() if isinstance(v, str) and v != "[REDACTED]"})
    if env:
        run_env.update({str(k): str(v) for k, v in env.items()})
    run_env.pop("AF_EVENT_FILE", None)
    ensure_agent_forensics_pythonpath(run_env)

    start = time.monotonic()
    try:
        completed = run_sandboxed(
            manifest.command, cwd=temp_root, env=run_env, timeout=timeout,
            sandbox=sandbox, docker_image=docker_image, docker_network=docker_network,
        )
        exit_code = completed.returncode
        stdout, stderr = completed.stdout, completed.stderr
    except subprocess.TimeoutExpired as exc:
        exit_code = 124
        stdout = _stream(exc.stdout)
        stderr = _stream(exc.stderr) + f"\nReplay timeout after {timeout}s"
    duration_ms = round((time.monotonic() - start) * 1000)
    result = ReplayResult(
        trace_id=manifest.trace_id,
        exit_code=exit_code,
        duration_ms=duration_ms,
        stdout=stdout,
        stderr=stderr,
        stdout_matches=sha256_text(stdout) == manifest.stdout_sha256,
        exit_code_matches=exit_code == manifest.exit_code,
        workspace=str(temp_root) if keep_workspace else None,
    )
    if not keep_workspace:
        shutil.rmtree(temp_root, ignore_errors=True)
    return result


def _stream(value: bytes | str | None) -> str:
    if value is None:
        return ""
    return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value
