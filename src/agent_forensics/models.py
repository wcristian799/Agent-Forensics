from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _known_values(cls: type, value: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    known_names = {item.name for item in fields(cls)}
    known = {key: item for key, item in value.items() if key in known_names}
    extra = {key: item for key, item in value.items() if key not in known_names}
    return known, extra


@dataclass(slots=True)
class Event:
    type: str
    name: str
    payload: dict[str, Any] = field(default_factory=dict)
    seq: int = 0
    timestamp: str = field(default_factory=utc_now)
    id: str = field(default_factory=lambda: uuid4().hex)
    parent_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "Event":
        if not isinstance(value, dict):
            raise TypeError("event must be an object")
        known, extra = _known_values(cls, value)
        if extra:
            payload = dict(known.get("payload") or {})
            payload.setdefault("_extensions", {}).update(extra)
            known["payload"] = payload
        return cls(**known)


@dataclass(slots=True)
class TraceManifest:
    trace_id: str
    name: str
    created_at: str
    status: str = "running"
    command: list[str] = field(default_factory=list)
    cwd: str = ""
    exit_code: int | None = None
    duration_ms: int | None = None
    stdout_sha256: str | None = None
    stderr_sha256: str | None = None
    workspace_archived: bool = False
    schema_version: str = "2.0"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "TraceManifest":
        if not isinstance(value, dict):
            raise TypeError("manifest must be an object")
        known, extra = _known_values(cls, value)
        if extra:
            metadata = dict(known.get("metadata") or {})
            metadata.setdefault("extensions", {}).update(extra)
            known["metadata"] = metadata
        return cls(**known)
