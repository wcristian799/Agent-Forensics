from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .integrity import write_integrity_manifest
from .interventions import (
    apply_intervention,
    candidate_kinds,
    intervenable_events,
    serialize_contexts,
    serialize_events,
    target_id,
)
from .models import Event, utc_now
from .storage import TraceBundle
from .sandbox import ensure_agent_forensics_pythonpath, run_sandboxed
from .workspace import safe_extract


@dataclass(slots=True)
class InterventionResult:
    target_id: str
    target_type: str
    kind: str
    successes: int
    trials: int
    success_rate: float
    causal_lift: float
    confidence: float
    mean_duration_ms: float
    replacement: Any = None
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "InterventionResult":
        return cls(**value)


@dataclass(slots=True)
class DiagnosisReport:
    trace_id: str
    generated_at: str
    baseline_success_rate: float
    baseline_trials: int
    candidates_evaluated: int
    top_cause: str | None
    top_cause_type: str | None
    top_confidence: float
    interventions: list[InterventionResult]
    configuration: dict[str, Any]
    cache_key: str = ""
    cached: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            **asdict(self),
            "interventions": [item.to_dict() for item in self.interventions],
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "DiagnosisReport":
        raw = dict(value)
        raw["interventions"] = [InterventionResult.from_dict(item) for item in raw.get("interventions", [])]
        raw.setdefault("cache_key", "")
        raw.setdefault("cached", False)
        return cls(**raw)


def diagnose_trace(
    trace: str | Path,
    *,
    trials: int = 3,
    timeout: float = 120,
    max_candidates: int = 50,
    workers: int = 4,
    use_cache: bool = True,
    sandbox: str | None = None,
    docker_image: str | None = None,
    docker_network: str | None = None,
) -> DiagnosisReport:
    if trials < 1:
        raise ValueError("trials must be >= 1")
    bundle = TraceBundle(trace)
    manifest = bundle.load_manifest()
    config = dict(manifest.metadata.get("diagnosis") or {})
    if sandbox is not None:
        config["sandbox"] = sandbox
    if docker_image is not None:
        config["docker_image"] = docker_image
    if docker_network is not None:
        config["docker_network"] = docker_network
    archive = bundle.artifact("workspace-before.tar.gz")
    if not archive.exists():
        raise FileNotFoundError("Diagnosis requires an archived workspace")
    events = intervenable_events(bundle.load_events())[:max_candidates]
    if not events:
        raise ValueError(
            "No intervenable events found. Instrument context, messages or tools with "
            "agent_forensics.sdk.context_item(), message() or tool_call()."
        )

    cache_key = _diagnosis_cache_key(events, config, trials=trials, timeout=timeout, max_candidates=max_candidates)
    diagnosis_path = bundle.artifact("diagnosis.json")
    if use_cache and diagnosis_path.is_file():
        try:
            cached_value = json.loads(diagnosis_path.read_text(encoding="utf-8"))
            if cached_value.get("cache_key") == cache_key:
                cached_value["cached"] = True
                return DiagnosisReport.from_dict(cached_value)
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            pass

    baseline = run_trials(bundle, events, config, trials=trials, timeout=timeout)
    baseline_rate = baseline["successes"] / trials
    jobs: list[tuple[str, str, str, Any, list[Event]]] = []
    for candidate in events:
        item_id = target_id(candidate)
        for kind in candidate_kinds(candidate):
            replacement = candidate.payload.get("replacement") if kind == "replace" else None
            jobs.append(
                (
                    item_id,
                    candidate.type,
                    kind,
                    replacement,
                    apply_intervention(events, item_id, kind, replacement),
                )
            )

    def evaluate(job: tuple[str, str, str, Any, list[Event]]) -> InterventionResult:
        item_id, event_type, kind, replacement, mutated = job
        outcome = run_trials(bundle, mutated, config, trials=trials, timeout=timeout)
        rate = outcome["successes"] / trials
        lift = rate - baseline_rate
        confidence = _confidence(lift, rate, trials)
        return InterventionResult(
            target_id=item_id,
            target_type=event_type,
            kind=kind,
            successes=outcome["successes"],
            trials=trials,
            success_rate=round(rate, 6),
            causal_lift=round(lift, 6),
            confidence=round(confidence, 6),
            mean_duration_ms=round(sum(outcome["durations"]) / max(1, trials), 3),
            replacement=replacement,
            errors=outcome["errors"],
        )

    results: list[InterventionResult] = []
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(jobs) or 1))) as executor:
        futures = [executor.submit(evaluate, job) for job in jobs]
        for future in as_completed(futures):
            results.append(future.result())

    results.sort(
        key=lambda item: (
            item.causal_lift,
            item.confidence,
            item.success_rate,
            item.target_id,
            item.kind,
        ),
        reverse=True,
    )
    top = results[0] if results and results[0].causal_lift > 0 else None
    report = DiagnosisReport(
        trace_id=manifest.trace_id,
        generated_at=utc_now(),
        baseline_success_rate=round(baseline_rate, 6),
        baseline_trials=trials,
        candidates_evaluated=len(results),
        top_cause=top.target_id if top else None,
        top_cause_type=top.target_type if top else None,
        top_confidence=top.confidence if top else 0.0,
        interventions=results,
        configuration=config,
        cache_key=cache_key,
        cached=False,
    )
    bundle.artifact("diagnosis.json").write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    bundle.append_event(
        Event(
            "diagnosis.complete",
            "counterfactual-diagnosis",
            {
                "top_cause": report.top_cause,
                "top_cause_type": report.top_cause_type,
                "top_confidence": report.top_confidence,
                "baseline_success_rate": report.baseline_success_rate,
                "candidates_evaluated": report.candidates_evaluated,
            },
        )
    )
    write_integrity_manifest(bundle.path)
    return report


def run_trials(
    bundle: TraceBundle,
    events: list[Event],
    config: dict[str, Any],
    *,
    trials: int,
    timeout: float,
) -> dict[str, Any]:
    """Evaluate an active event set.

    The legacy context payload remains available in ``AF_CONTEXT_JSON``.  All
    mutable event types are additionally exposed through ``AF_INTERVENTION_JSON``.
    """
    if config.get("evaluator") == "claims":
        return _run_claims_evaluator(events, config, trials)

    successes = 0
    durations: list[int] = []
    errors: list[str] = []
    manifest = bundle.load_manifest()
    command = config.get("command") or manifest.command
    success_exit_code = int(config.get("success_exit_code", 0))
    context_env = str(config.get("context_env", "AF_CONTEXT_JSON"))
    event_env = str(config.get("event_env", "AF_INTERVENTION_JSON"))
    context_payload = serialize_contexts(events)
    event_payload = serialize_events(events)

    for _ in range(trials):
        temp_root = Path(tempfile.mkdtemp(prefix=f"{manifest.trace_id}-cf-"))
        try:
            safe_extract(bundle.artifact("workspace-before.tar.gz"), temp_root)
            env = os.environ.copy()
            env[context_env] = json.dumps(context_payload, ensure_ascii=False)
            env[event_env] = json.dumps(event_payload, ensure_ascii=False)
            env["AF_DIAGNOSIS_MODE"] = "1"
            env.pop("AF_EVENT_FILE", None)
            ensure_agent_forensics_pythonpath(env)
            started = time.monotonic()
            completed = run_sandboxed(
                list(command), cwd=temp_root, env=env, timeout=timeout,
                sandbox=str(config.get("sandbox", "local")),
                docker_image=str(config.get("docker_image", "python:3.13-slim")),
                docker_network=str(config.get("docker_network", "none")),
            )
            durations.append(round((time.monotonic() - started) * 1000))
            if completed.returncode == success_exit_code:
                successes += 1
            elif completed.stderr:
                errors.append(completed.stderr[-500:])
        except (subprocess.SubprocessError, OSError, ValueError) as exc:
            durations.append(0)
            errors.append(str(exc))
        finally:
            shutil.rmtree(temp_root, ignore_errors=True)
    return {"successes": successes, "durations": durations, "errors": errors[:5]}


def _run_claims_evaluator(events: list[Event], config: dict[str, Any], trials: int) -> dict[str, Any]:
    """Deterministic structured oracle used by synthetic benchmarks."""
    expected = config.get("expected_claims")
    if not isinstance(expected, dict):
        raise ValueError("claims evaluator requires diagnosis.expected_claims")
    claims: dict[str, Any] = {}
    errors: list[str] = []
    for event in events:
        if event.type == "context.item":
            raw = event.payload.get("content", "")
        elif event.type == "tool.call":
            raw = event.payload.get("result")
        elif event.type == "agent.message":
            raw = event.payload.get("content")
        else:
            continue
        try:
            value = json.loads(raw) if isinstance(raw, str) else raw
            if isinstance(value, dict) and isinstance(value.get("claims"), dict):
                claims.update(value["claims"])
        except (json.JSONDecodeError, TypeError) as exc:
            errors.append(str(exc))
    success = all(claims.get(key) == value for key, value in expected.items())
    return {
        "successes": trials if success else 0,
        "durations": [0 for _ in range(trials)],
        "errors": errors[:5],
    }


def _diagnosis_cache_key(
    events: list[Event],
    config: dict[str, Any],
    *,
    trials: int,
    timeout: float,
    max_candidates: int,
) -> str:
    value = {
        "events": [event.to_dict() for event in events],
        "config": config,
        "trials": trials,
        "timeout": timeout,
        "max_candidates": max_candidates,
    }
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _confidence(lift: float, success_rate: float, trials: int) -> float:
    if lift <= 0:
        return 0.0
    repeatability = math.sqrt(trials / (trials + 2))
    return min(1.0, max(0.0, lift * repeatability * (0.5 + 0.5 * success_rate)))
