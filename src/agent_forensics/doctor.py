from __future__ import annotations

import os
import platform
import shutil
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .version import __version__


@dataclass(slots=True)
class DoctorCheck:
    name: str
    ok: bool
    detail: str
    required: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class DoctorReport:
    version: str
    platform: str
    healthy: bool
    checks: list[DoctorCheck]

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "platform": self.platform,
            "healthy": self.healthy,
            "checks": [check.to_dict() for check in self.checks],
        }


def run_doctor(store: str | Path = ".af/traces") -> DoctorReport:
    checks: list[DoctorCheck] = []
    version_ok = sys.version_info >= (3, 11)
    checks.append(DoctorCheck("python", version_ok, platform.python_version()))
    checks.append(DoctorCheck("git", shutil.which("git") is not None, shutil.which("git") or "not found", required=False))
    checks.append(DoctorCheck("docker", shutil.which("docker") is not None, shutil.which("docker") or "not found", required=False))

    store_path = Path(store).expanduser().resolve()
    try:
        store_path.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(prefix="af-doctor-", dir=store_path, delete=True):
            pass
        writable = True
        detail = str(store_path)
    except OSError as exc:
        writable = False
        detail = str(exc)
    checks.append(DoctorCheck("trace_store_writable", writable, detail))

    for module, extra in (("boto3", "s3"), ("psycopg", "postgres"), ("cryptography", "crypto")):
        try:
            __import__(module)
            found = True
        except ImportError:
            found = False
        checks.append(DoctorCheck(f"optional_{extra}", True, "installed" if found else "not installed", required=False))

    for variable in ("GITHUB_TOKEN", "GITLAB_TOKEN", "SLACK_WEBHOOK_URL", "AF_S3_ENDPOINT_URL"):
        checks.append(DoctorCheck(f"integration_{variable.lower()}", True, "configured" if os.environ.get(variable) else "not configured", required=False))

    if os.environ.get("AF_SERVER_TOKEN"):
        checks.append(DoctorCheck("server_token", True, "AF_SERVER_TOKEN configured", required=False))
    else:
        checks.append(DoctorCheck("server_token", True, "not configured (required only for remote bind)", required=False))

    healthy = all(check.ok for check in checks if check.required)
    return DoctorReport(__version__, platform.platform(), healthy, checks)
