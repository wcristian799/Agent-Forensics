from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence


@dataclass(slots=True)
class SandboxResult:
    returncode: int
    stdout: str
    stderr: str


def run_sandboxed(
    command: Sequence[str],
    *,
    cwd: str | Path,
    env: Mapping[str, str],
    timeout: float | None,
    sandbox: str = "local",
    docker_image: str = "python:3.13-slim",
    docker_network: str = "none",
    docker_memory: str = "1g",
    docker_cpus: str = "1.0",
) -> SandboxResult:
    if sandbox == "local":
        completed = subprocess.run(list(command), cwd=cwd, env=dict(env), capture_output=True, text=True, errors="replace", timeout=timeout, check=False)
        return SandboxResult(completed.returncode, completed.stdout, completed.stderr)
    if sandbox != "docker":
        raise ValueError("sandbox must be local or docker")
    if not shutil.which("docker"):
        raise RuntimeError("Docker is not installed or not available on PATH")

    workspace = Path(cwd).resolve()
    args = [
        "docker", "run", "--rm", "--init",
        "--network", docker_network,
        "--memory", docker_memory,
        "--cpus", docker_cpus,
        "--pids-limit", "256",
        "--security-opt", "no-new-privileges",
        "-v", f"{workspace}:/workspace",
        "-w", "/workspace",
    ]
    for key, value in sorted(env.items()):
        if key.startswith("AF_") or key in {"CI", "LANG", "LC_ALL", "PYTHONUNBUFFERED"}:
            args.extend(["-e", f"{key}={value}"])
    args.append(docker_image)
    args.extend(command)
    completed = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=timeout, check=False)
    return SandboxResult(completed.returncode, completed.stdout, completed.stderr)


def ensure_agent_forensics_pythonpath(env: dict[str, str]) -> None:
    """Add the installed/source package parent as an absolute PYTHONPATH entry."""
    package_parent = str(Path(__file__).resolve().parents[1])
    values: list[str] = []
    for raw in env.get("PYTHONPATH", "").split(os.pathsep):
        if not raw:
            continue
        path = Path(raw)
        values.append(str(path.resolve()) if not path.is_absolute() else str(path))
    if package_parent not in values:
        values.insert(0, package_parent)
    env["PYTHONPATH"] = os.pathsep.join(values)
