from __future__ import annotations

import io
import json
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .storage import TraceBundle


class TraceBackend(Protocol):
    def put(self, trace: str | Path) -> str: ...


@dataclass(slots=True)
class LocalDirectoryBackend:
    root: Path

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def put(self, trace: str | Path) -> str:
        import shutil

        bundle = TraceBundle(trace)
        destination = self.root / bundle.load_manifest().trace_id
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(bundle.path, destination)
        return str(destination)


class S3TraceBackend:
    def __init__(self, bucket: str, *, prefix: str = "agent-forensics", client: Any = None, endpoint_url: str | None = None, region: str | None = None):
        self.bucket = bucket
        self.prefix = prefix.strip("/")
        if client is None:
            try:
                import boto3  # type: ignore
            except ImportError as exc:
                raise RuntimeError("Install agent-forensics[s3] to use the S3 backend") from exc
            client = boto3.client("s3", endpoint_url=endpoint_url, region_name=region)
        self.client = client

    def put(self, trace: str | Path) -> str:
        bundle = TraceBundle(trace)
        trace_id = bundle.load_manifest().trace_id
        for path in sorted(bundle.path.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(bundle.path).as_posix()
            key = "/".join(part for part in (self.prefix, trace_id, relative) if part)
            self.client.upload_file(str(path), self.bucket, key)
        return f"s3://{self.bucket}/{self.prefix}/{trace_id}/"


class PostgresTraceBackend:
    """Store each portable trace as a single compressed byte artifact."""

    def __init__(self, connection: Any):
        self.connection = connection

    @classmethod
    def connect(cls, dsn: str) -> "PostgresTraceBackend":
        try:
            import psycopg  # type: ignore
        except ImportError as exc:
            raise RuntimeError("Install agent-forensics[postgres] to use PostgreSQL") from exc
        return cls(psycopg.connect(dsn))

    def ensure_schema(self) -> None:
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_forensics_traces (
                    trace_id TEXT PRIMARY KEY,
                    created_at TIMESTAMPTZ NOT NULL,
                    manifest JSONB NOT NULL,
                    bundle BYTEA NOT NULL
                )
                """
            )
        self.connection.commit()

    def put(self, trace: str | Path) -> str:
        bundle = TraceBundle(trace)
        manifest = bundle.load_manifest()
        archive = _bundle_bytes(bundle.path)
        self.ensure_schema()
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO agent_forensics_traces(trace_id, created_at, manifest, bundle)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT(trace_id) DO UPDATE SET
                    created_at = EXCLUDED.created_at,
                    manifest = EXCLUDED.manifest,
                    bundle = EXCLUDED.bundle
                """,
                (manifest.trace_id, manifest.created_at, json.dumps(manifest.to_dict()), archive),
            )
        self.connection.commit()
        return f"postgres://agent_forensics_traces/{manifest.trace_id}"


def push_trace(
    trace: str | Path,
    *,
    backend: str,
    destination: str | None = None,
    bucket: str | None = None,
    prefix: str = "agent-forensics",
    dsn: str | None = None,
    endpoint_url: str | None = None,
    region: str | None = None,
) -> str:
    normalized = backend.lower()
    if normalized == "local":
        if not destination:
            raise ValueError("local backend requires destination")
        return LocalDirectoryBackend(destination).put(trace)
    if normalized == "s3":
        if not bucket:
            raise ValueError("s3 backend requires bucket")
        return S3TraceBackend(bucket, prefix=prefix, endpoint_url=endpoint_url, region=region).put(trace)
    if normalized in {"postgres", "postgresql"}:
        if not dsn:
            raise ValueError("postgres backend requires dsn")
        return PostgresTraceBackend.connect(dsn).put(trace)
    raise ValueError("backend must be local, s3 or postgres")


def _bundle_bytes(root: Path) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for path in sorted(root.rglob("*")):
            archive.add(path, arcname=path.relative_to(root).as_posix(), recursive=False)
    return buffer.getvalue()
