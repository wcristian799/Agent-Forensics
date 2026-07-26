from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Iterable

from .models import Event, TraceManifest


class TraceBundle:
    """Portable trace directory containing metadata, events and artifacts."""

    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser().resolve()
        self.manifest_path = self.path / "manifest.json"
        self.events_path = self.path / "events.jsonl"

    @classmethod
    def create(cls, store: str | Path, manifest: TraceManifest) -> "TraceBundle":
        bundle = cls(Path(store) / manifest.trace_id)
        bundle.path.mkdir(parents=True, exist_ok=False)
        bundle.save_manifest(manifest)
        bundle.events_path.touch()
        return bundle

    def save_manifest(self, manifest: TraceManifest) -> None:
        self.path.mkdir(parents=True, exist_ok=True)
        _atomic_json(self.manifest_path, manifest.to_dict())

    def load_manifest(self) -> TraceManifest:
        if not self.manifest_path.is_file():
            raise FileNotFoundError(self.manifest_path)
        with self.manifest_path.open("r", encoding="utf-8") as handle:
            return TraceManifest.from_dict(json.load(handle))

    def append_event(self, event: Event) -> Event:
        self.path.mkdir(parents=True, exist_ok=True)
        if event.seq <= 0:
            event.seq = self.event_count() + 1
        with self.events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event.to_dict(), ensure_ascii=False, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        return event

    def append_events(self, events: Iterable[Event]) -> None:
        for event in events:
            self.append_event(event)

    def load_events(self) -> list[Event]:
        if not self.events_path.exists():
            return []
        events: list[Event] = []
        with self.events_path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    events.append(Event.from_dict(json.loads(line)))
                except (json.JSONDecodeError, TypeError, ValueError) as exc:
                    raise ValueError(f"Invalid event at line {line_number}: {exc}") from exc
        return events

    def event_count(self) -> int:
        if not self.events_path.exists():
            return 0
        with self.events_path.open("r", encoding="utf-8") as handle:
            return sum(1 for line in handle if line.strip())

    def artifact(self, name: str) -> Path:
        candidate = Path(name)
        if candidate.is_absolute() or any(part in {"", ".", ".."} for part in candidate.parts):
            raise ValueError(f"Invalid artifact name: {name!r}")
        path = (self.path / candidate).resolve()
        if self.path not in path.parents:
            raise ValueError(f"Artifact escapes trace directory: {name!r}")
        return path


def _atomic_json(path: Path, value: object) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temp.replace(path)
