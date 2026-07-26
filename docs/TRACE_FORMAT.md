# Stable Trace Format 2.0

Agent Forensics 1.0 writes trace schema `2.0`. Preview schema `1.1` remains readable.

## Directory

A trace is a directory named by `trace_id` containing:

- `manifest.json`;
- `events.jsonl`;
- execution and workspace artifacts;
- `integrity.json`.

## Manifest

Required fields:

```json
{
  "trace_id": "af_20260726_120000_deadbeef",
  "name": "agent-run",
  "created_at": "2026-07-26T12:00:00+00:00",
  "status": "failed",
  "command": ["python3", "agent.py"],
  "cwd": "/original/workspace",
  "schema_version": "2.0",
  "metadata": {}
}
```

Readers preserve unknown top-level fields under `metadata.extensions`. Writers must not depend on extension fields being understood by older readers.

## Events

Each line in `events.jsonl` is one JSON object:

```json
{
  "id": "hex-id",
  "seq": 1,
  "timestamp": "2026-07-26T12:00:00+00:00",
  "type": "context.item",
  "name": "ctx-contract",
  "parent_id": null,
  "payload": {}
}
```

Stable intervenable events:

| Type | Stable target | Mutable value |
|---|---|---|
| `context.item` | `payload.item_id` | `payload.content` |
| `agent.message` | `payload.message_id` | `payload.content` |
| `tool.call` | `payload.call_id` | `payload.result` |

Unknown event top-level fields are preserved in `payload._extensions`.

## Integrity manifest

`integrity.json` uses schema `agent-forensics.integrity/v1`:

```json
{
  "schema": "agent-forensics.integrity/v1",
  "generated_at": "...",
  "files": {
    "manifest.json": {"sha256": "...", "size": 123}
  }
}
```

The integrity file does not hash itself. `af verify` checks missing, modified and optionally untracked files.

## Portable `.aftrace`

An `.aftrace` is a gzip-compressed POSIX tar containing exactly one trace directory. Import requires:

1. safe extraction;
2. strict trace validation;
3. successful integrity verification;
4. no untracked files.

Extraction rejects traversal, symbolic/hard links, device entries, excessive member counts and excessive declared expansion size.
