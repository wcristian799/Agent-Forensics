from __future__ import annotations

"""Shared intervention primitives.

The original prototype only treated ``context.item`` events as mutable inputs.  This
module makes the intervention model explicit and extends it to agent messages and
tool outputs while preserving the old ``AF_CONTEXT_JSON`` adapter contract.
"""

from dataclasses import dataclass
from typing import Any, Iterable

from .models import Event


@dataclass(frozen=True, slots=True)
class EventSpec:
    id_key: str
    value_key: str


EVENT_SPECS: dict[str, EventSpec] = {
    "context.item": EventSpec("item_id", "content"),
    "agent.message": EventSpec("message_id", "content"),
    "tool.call": EventSpec("call_id", "result"),
}


def intervenable_events(events: Iterable[Event]) -> list[Event]:
    return [event for event in events if event.type in EVENT_SPECS]


def target_id(event: Event) -> str:
    spec = EVENT_SPECS.get(event.type)
    if spec is None:
        return event.id
    return str(event.payload.get(spec.id_key) or event.name or event.id)


def value_of(event: Event) -> Any:
    spec = EVENT_SPECS[event.type]
    return event.payload.get(spec.value_key)


def candidate_kinds(event: Event) -> list[str]:
    kinds = ["remove"]
    if "replacement" in event.payload:
        kinds.append("replace")
    return kinds


def apply_intervention(
    events: Iterable[Event],
    target: str,
    kind: str,
    replacement: Any = None,
) -> list[Event]:
    output: list[Event] = []
    found = False
    for event in events:
        if target_id(event) != target:
            output.append(event)
            continue
        found = True
        if kind == "remove":
            continue
        if kind == "replace":
            spec = EVENT_SPECS.get(event.type)
            if spec is None:
                raise ValueError(f"Event type is not replaceable: {event.type}")
            payload = dict(event.payload)
            payload[spec.value_key] = replacement
            payload["intervention"] = "replace"
            output.append(Event.from_dict({**event.to_dict(), "payload": payload}))
            continue
        raise ValueError(f"Unsupported intervention kind: {kind}")
    if not found:
        raise ValueError(f"Intervention target not found: {target}")
    return output


def serialize_events(events: Iterable[Event]) -> list[dict[str, Any]]:
    """Produce a framework-neutral active-input representation."""
    serialized: list[dict[str, Any]] = []
    for event in events:
        if event.type not in EVENT_SPECS:
            continue
        spec = EVENT_SPECS[event.type]
        serialized.append(
            {
                "event_id": event.id,
                "event_type": event.type,
                "target_id": target_id(event),
                "name": event.name,
                "value": event.payload.get(spec.value_key),
                "source": event.payload.get("source", "unknown"),
                "metadata": event.payload.get("metadata", {}),
                "payload": event.payload,
            }
        )
    return serialized


def serialize_contexts(events: Iterable[Event]) -> list[dict[str, Any]]:
    """Backward-compatible context-only payload for existing agents."""
    return [
        {
            "item_id": target_id(event),
            "content": event.payload.get("content", ""),
            "source": event.payload.get("source", "unknown"),
            "metadata": event.payload.get("metadata", {}),
        }
        for event in events
        if event.type == "context.item"
    ]
