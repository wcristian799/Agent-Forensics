from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping
from urllib.request import Request, urlopen

from .storage import TraceBundle
from .version import __version__


def export_trace_json(trace: str | Path, output: str | Path) -> Path:
    bundle = TraceBundle(trace)
    value = {
        "manifest": bundle.load_manifest().to_dict(),
        "events": [event.to_dict() for event in bundle.load_events()],
        "artifacts": sorted(path.name for path in bundle.path.iterdir() if path.is_file()),
    }
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    return output_path


def otel_payload(trace: str | Path, *, service_name: str = "agent-forensics") -> dict[str, Any]:
    bundle = TraceBundle(trace)
    manifest = bundle.load_manifest()
    events = bundle.load_events()
    trace_id = hashlib.sha256(manifest.trace_id.encode("utf-8")).hexdigest()[:32]
    spans: list[dict[str, Any]] = []
    for event in events:
        start = _nanos(event.timestamp)
        span_id = hashlib.sha256(event.id.encode("utf-8")).hexdigest()[:16]
        parent_span_id = hashlib.sha256(event.parent_id.encode("utf-8")).hexdigest()[:16] if event.parent_id else ""
        attributes = [
            _attribute("agent_forensics.event.type", event.type),
            _attribute("agent_forensics.event.seq", event.seq),
            _attribute("agent_forensics.event.payload", json.dumps(event.payload, ensure_ascii=False, default=str)),
            _attribute("agent_forensics.trace.status", manifest.status),
        ]
        spans.append(
            {
                "traceId": trace_id,
                "spanId": span_id,
                "parentSpanId": parent_span_id,
                "name": f"{event.type}:{event.name}",
                "kind": 1,
                "startTimeUnixNano": str(start),
                "endTimeUnixNano": str(start + 1_000_000),
                "attributes": attributes,
                "status": {"code": 1 if event.type.endswith("error") else 0},
            }
        )
    return {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        _attribute("service.name", service_name),
                        _attribute("agent_forensics.trace_id", manifest.trace_id),
                        _attribute("agent_forensics.schema_version", manifest.schema_version),
                    ]
                },
                "scopeSpans": [
                    {
                        "scope": {"name": "agent-forensics", "version": __version__},
                        "spans": spans,
                    }
                ],
            }
        ]
    }


def export_otel(
    trace: str | Path,
    output: str | Path | None = None,
    *,
    endpoint: str | None = None,
    headers: Mapping[str, str] | None = None,
    service_name: str = "agent-forensics",
) -> dict[str, Any]:
    payload = otel_payload(trace, service_name=service_name)
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if output is not None:
        output_path = Path(output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(body)
    if endpoint:
        request_headers = {"content-type": "application/json", **dict(headers or {})}
        request = Request(endpoint, data=body, headers=request_headers, method="POST")
        with urlopen(request, timeout=30) as response:
            if response.status >= 300:
                raise ValueError(f"OTLP endpoint returned HTTP {response.status}")
    return payload


def export_causal_graph(trace: str | Path, output: str | Path) -> Path:
    bundle = TraceBundle(trace)
    events = bundle.load_events()
    nodes = [
        {"id": event.id, "type": event.type, "name": event.name, "seq": event.seq, "payload": event.payload}
        for event in events
    ]
    edges: list[dict[str, str]] = []
    previous = None
    for event in events:
        if event.parent_id:
            edges.append({"source": event.parent_id, "target": event.id, "kind": "parent"})
        elif previous:
            edges.append({"source": previous, "target": event.id, "kind": "sequence"})
        previous = event.id
    value = {"nodes": nodes, "edges": edges}
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    return output_path


def _attribute(key: str, value: Any) -> dict[str, Any]:
    if isinstance(value, bool):
        encoded = {"boolValue": value}
    elif isinstance(value, int):
        encoded = {"intValue": str(value)}
    elif isinstance(value, float):
        encoded = {"doubleValue": value}
    else:
        encoded = {"stringValue": str(value)}
    return {"key": key, "value": encoded}


def _nanos(value: str) -> int:
    return int(datetime.fromisoformat(value).timestamp() * 1_000_000_000)
