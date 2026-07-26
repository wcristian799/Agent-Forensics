from __future__ import annotations

import json
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator
from uuid import uuid4

from .models import Event, utc_now
from .redaction import redact_value


def emit(event_type: str, name: str, payload: dict[str, Any] | None = None, parent_id: str | None = None) -> str:
    """Emit an event from an instrumented agent process.

    The recorder injects ``AF_EVENT_FILE``. Outside a recording session this is a
    no-op, allowing instrumentation to remain in normal application code.
    """
    event_file = os.environ.get("AF_EVENT_FILE")
    event = Event(
        type=event_type,
        name=name,
        payload=redact_value(payload or {}),
        parent_id=parent_id,
        timestamp=utc_now(),
    )
    if not event_file:
        return event.id
    path = Path(event_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event.to_dict(), ensure_ascii=False, sort_keys=True) + "\n")
    return event.id


def context_item(
    item_id: str,
    content: str,
    *,
    source: str = "unknown",
    replacement: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    payload: dict[str, Any] = {
        "item_id": item_id,
        "content": content,
        "source": source,
        "metadata": metadata or {},
    }
    if replacement is not None:
        payload["replacement"] = replacement
    return emit("context.item", item_id, payload)


def message(
    role: str,
    content: Any,
    *,
    message_id: str | None = None,
    source: str = "agent",
    replacement: Any = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    """Record a mutable agent/user/system message."""
    resolved_id = message_id or f"msg-{uuid4().hex[:12]}"
    payload: dict[str, Any] = {
        "message_id": resolved_id,
        "role": role,
        "content": content,
        "source": source,
        "metadata": metadata or {},
    }
    if replacement is not None:
        payload["replacement"] = replacement
    return emit("agent.message", role, payload)


def tool_call(
    name: str,
    arguments: dict[str, Any],
    result: Any = None,
    *,
    ok: bool = True,
    call_id: str | None = None,
    source: str = "tool",
    replacement: Any = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    """Record a mutable tool result.

    ``replacement`` is an optional known-good result used by counterfactual
    diagnosis.  Removal and replacement are both supported by ``af diagnose``.
    """
    resolved_id = call_id or f"tool-{uuid4().hex[:12]}"
    payload: dict[str, Any] = {
        "call_id": resolved_id,
        "arguments": arguments,
        "result": result,
        "ok": ok,
        "source": source,
        "metadata": metadata or {},
    }
    if replacement is not None:
        payload["replacement"] = replacement
    return emit("tool.call", name, payload)


def decision(name: str, rationale: str, choice: Any) -> str:
    return emit("agent.decision", name, {"rationale": rationale, "choice": choice})


def active_intervention_events() -> list[dict[str, Any]]:
    """Read framework-neutral inputs supplied by the diagnosis runner."""
    raw = os.environ.get("AF_INTERVENTION_JSON", "[]")
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return value if isinstance(value, list) else []


@contextmanager
def span(name: str, payload: dict[str, Any] | None = None) -> Iterator[str]:
    span_id = emit("span.start", name, payload)
    try:
        yield span_id
    except Exception as exc:
        emit("span.error", name, {"error": repr(exc)}, parent_id=span_id)
        raise
    else:
        emit("span.end", name, {}, parent_id=span_id)


def instrument_tool(name: str | None = None, *, replacement: Any = None):
    """Decorator for synchronous and asynchronous tool functions."""
    import functools
    import inspect

    def decorate(fn):
        resolved_name = name or getattr(fn, "__name__", "tool")
        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapped(*args: Any, **kwargs: Any):
                call_id = f"tool-{uuid4().hex[:12]}"
                arguments = {"args": list(args), "kwargs": kwargs}
                emit("tool.start", resolved_name, {"call_id": call_id, "arguments": arguments})
                try:
                    result = await fn(*args, **kwargs)
                except Exception as exc:
                    tool_call(resolved_name, arguments, {"error": repr(exc)}, ok=False, call_id=call_id)
                    raise
                tool_call(resolved_name, arguments, result, call_id=call_id, replacement=replacement)
                return result
            return async_wrapped

        @functools.wraps(fn)
        def wrapped(*args: Any, **kwargs: Any):
            call_id = f"tool-{uuid4().hex[:12]}"
            arguments = {"args": list(args), "kwargs": kwargs}
            emit("tool.start", resolved_name, {"call_id": call_id, "arguments": arguments})
            try:
                result = fn(*args, **kwargs)
            except Exception as exc:
                tool_call(resolved_name, arguments, {"error": repr(exc)}, ok=False, call_id=call_id)
                raise
            tool_call(resolved_name, arguments, result, call_id=call_id, replacement=replacement)
            return result
        return wrapped

    return decorate


def instrument_agent(name: str | None = None):
    """Decorator that records an agent run span around sync or async callables."""
    import functools
    import inspect

    def decorate(fn):
        resolved_name = name or getattr(fn, "__name__", "agent")
        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapped(*args: Any, **kwargs: Any):
                with span(f"agent:{resolved_name}", {"arguments": {"args": list(args), "kwargs": kwargs}}):
                    return await fn(*args, **kwargs)
            return async_wrapped

        @functools.wraps(fn)
        def wrapped(*args: Any, **kwargs: Any):
            with span(f"agent:{resolved_name}", {"arguments": {"args": list(args), "kwargs": kwargs}}):
                return fn(*args, **kwargs)
        return wrapped

    return decorate
