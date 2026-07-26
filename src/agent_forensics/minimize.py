from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

from .diagnosis import run_trials
from .integrity import write_integrity_manifest
from .interventions import intervenable_events, target_id
from .models import Event, utc_now
from .storage import TraceBundle


@dataclass(slots=True)
class MinimizedTraceReport:
    trace_id: str
    generated_at: str
    original_inputs: int
    minimal_inputs: int
    reduction_ratio: float
    evaluations: int
    trials: int
    max_success_rate: float
    selected: list[dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def minimize_failure(
    trace: str | Path,
    *,
    trials: int = 1,
    timeout: float = 120,
    max_success_rate: float = 0.0,
    max_candidates: int = 100,
) -> MinimizedTraceReport:
    """Find a 1-minimal subset of mutable inputs that still reproduces failure.

    This is classic ``ddmin`` adapted to agent inputs.  A subset is considered
    failing when its measured success rate is at most ``max_success_rate``.
    """
    if trials < 1:
        raise ValueError("trials must be >= 1")
    if not 0.0 <= max_success_rate <= 1.0:
        raise ValueError("max_success_rate must be between 0 and 1")
    bundle = TraceBundle(trace)
    manifest = bundle.load_manifest()
    config = dict(manifest.metadata.get("diagnosis") or {})
    candidates = intervenable_events(bundle.load_events())[:max_candidates]
    if not candidates:
        raise ValueError("No intervenable events found")

    evaluations = 0
    cache: dict[tuple[str, ...], bool] = {}

    def fails(subset: list[Event]) -> bool:
        nonlocal evaluations
        key = tuple(event.id for event in subset)
        if key in cache:
            return cache[key]
        evaluations += 1
        outcome = run_trials(bundle, subset, config, trials=trials, timeout=timeout)
        success_rate = outcome["successes"] / trials
        value = success_rate <= max_success_rate
        cache[key] = value
        return value

    if not fails(candidates):
        raise ValueError("The recorded active input set does not reproduce a failure under the configured evaluator")

    minimal = _ddmin(candidates, fails)
    selected = [
        {"target_id": target_id(event), "event_type": event.type, "event_id": event.id}
        for event in minimal
    ]
    report = MinimizedTraceReport(
        trace_id=manifest.trace_id,
        generated_at=utc_now(),
        original_inputs=len(candidates),
        minimal_inputs=len(minimal),
        reduction_ratio=round(1 - (len(minimal) / len(candidates)), 6),
        evaluations=evaluations,
        trials=trials,
        max_success_rate=max_success_rate,
        selected=selected,
    )
    bundle.artifact("minimal-failing-trace.json").write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    bundle.artifact("minimal-failing-events.jsonl").write_text(
        "".join(json.dumps(event.to_dict(), ensure_ascii=False, sort_keys=True) + "\n" for event in minimal),
        encoding="utf-8",
    )
    write_integrity_manifest(bundle.path)
    return report


def _ddmin(items: list[Event], test: Callable[[list[Event]], bool]) -> list[Event]:
    current = list(items)
    granularity = 2
    while len(current) >= 2:
        chunks = _split(current, granularity)
        reduced = False
        for chunk in chunks:
            if chunk and test(chunk):
                current = chunk
                granularity = 2
                reduced = True
                break
        if reduced:
            continue
        for chunk in chunks:
            chunk_ids = {event.id for event in chunk}
            complement = [event for event in current if event.id not in chunk_ids]
            if complement and test(complement):
                current = complement
                granularity = max(2, granularity - 1)
                reduced = True
                break
        if reduced:
            continue
        if granularity >= len(current):
            break
        granularity = min(len(current), granularity * 2)
    return current


def _split(items: list[Event], parts: int) -> list[list[Event]]:
    parts = max(1, min(parts, len(items)))
    quotient, remainder = divmod(len(items), parts)
    result: list[list[Event]] = []
    start = 0
    for index in range(parts):
        size = quotient + (1 if index < remainder else 0)
        result.append(items[start : start + size])
        start += size
    return result
