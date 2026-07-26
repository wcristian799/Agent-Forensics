from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .interventions import EVENT_SPECS, target_id
from .models import Event, TraceManifest
from .storage import TraceBundle

TRACE_SCHEMA_VERSION = "2.0"
SUPPORTED_TRACE_SCHEMAS = {"1.1", TRACE_SCHEMA_VERSION}


@dataclass(slots=True)
class ValidationIssue:
    level: str
    code: str
    message: str
    path: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"level": self.level, "code": self.code, "message": self.message, "path": self.path}


@dataclass(slots=True)
class ValidationReport:
    valid: bool
    trace_id: str | None
    schema_version: str | None
    event_count: int
    issues: list[ValidationIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "trace_id": self.trace_id,
            "schema_version": self.schema_version,
            "event_count": self.event_count,
            "issues": [issue.to_dict() for issue in self.issues],
        }


def validate_trace(trace: str | Path, *, strict: bool = False) -> ValidationReport:
    bundle = TraceBundle(trace)
    issues: list[ValidationIssue] = []
    manifest: TraceManifest | None = None
    events: list[Event] = []

    try:
        manifest = bundle.load_manifest()
    except (OSError, ValueError, TypeError) as exc:
        issues.append(ValidationIssue("error", "manifest.invalid", str(exc), "manifest.json"))

    try:
        events = bundle.load_events()
    except (OSError, ValueError, TypeError) as exc:
        issues.append(ValidationIssue("error", "events.invalid", str(exc), "events.jsonl"))

    if manifest is not None:
        if not manifest.trace_id.strip():
            issues.append(ValidationIssue("error", "manifest.trace_id", "trace_id must not be empty", "manifest.json"))
        if manifest.schema_version not in SUPPORTED_TRACE_SCHEMAS:
            level = "error" if strict else "warning"
            issues.append(
                ValidationIssue(
                    level,
                    "manifest.schema_version",
                    f"unsupported schema version {manifest.schema_version!r}; supported: {sorted(SUPPORTED_TRACE_SCHEMAS)}",
                    "manifest.json",
                )
            )
        if not isinstance(manifest.command, list) or any(not isinstance(part, str) for part in manifest.command):
            issues.append(ValidationIssue("error", "manifest.command", "command must be a list of strings", "manifest.json"))
        if manifest.status not in {"running", "passed", "failed", "cancelled"}:
            issues.append(ValidationIssue("warning", "manifest.status", f"unrecognized status {manifest.status!r}", "manifest.json"))

    seen_ids: set[str] = set()
    seen_seq: set[int] = set()
    targets: dict[tuple[str, str], int] = {}
    for index, event in enumerate(events, start=1):
        location = f"events.jsonl:{index}"
        if not event.id:
            issues.append(ValidationIssue("error", "event.id", "event id must not be empty", location))
        elif event.id in seen_ids:
            issues.append(ValidationIssue("error", "event.id.duplicate", f"duplicate event id {event.id}", location))
        seen_ids.add(event.id)
        if event.seq <= 0:
            issues.append(ValidationIssue("error", "event.seq", "sequence must be positive", location))
        elif event.seq in seen_seq:
            issues.append(ValidationIssue("error", "event.seq.duplicate", f"duplicate sequence {event.seq}", location))
        seen_seq.add(event.seq)
        if event.parent_id and event.parent_id == event.id:
            issues.append(ValidationIssue("error", "event.parent.self", "event cannot be its own parent", location))
        if event.type in EVENT_SPECS:
            key = (event.type, target_id(event))
            targets[key] = targets.get(key, 0) + 1

    for (event_type, identifier), count in sorted(targets.items()):
        if count > 1:
            issues.append(
                ValidationIssue(
                    "warning",
                    "intervention.target.duplicate",
                    f"{count} intervenable events share target {identifier!r} for {event_type}",
                    "events.jsonl",
                )
            )

    errors = [issue for issue in issues if issue.level == "error"]
    return ValidationReport(
        valid=not errors,
        trace_id=manifest.trace_id if manifest else None,
        schema_version=manifest.schema_version if manifest else None,
        event_count=len(events),
        issues=issues,
    )
