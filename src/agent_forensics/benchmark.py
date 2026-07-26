from __future__ import annotations

import json
import tempfile
import time
from dataclasses import asdict, dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any

from .diagnosis import diagnose_trace
from .integrity import write_integrity_manifest
from .models import Event, TraceManifest, utc_now
from .storage import TraceBundle
from .workspace import archive_workspace, snapshot_tree


@dataclass(slots=True)
class CaseResult:
    case_id: str
    category: str
    expected_cause: str
    expected_type: str
    predicted_cause: str | None
    predicted_type: str | None
    top1_correct: bool
    baseline_predicted: str | None
    baseline_correct: bool
    interventions: int
    elapsed_ms: int
    trace_path: str


@dataclass(slots=True)
class BenchmarkReport:
    cases: int
    trials_per_intervention: int
    workers: int
    causal_top1_accuracy: float
    heuristic_top1_accuracy: float
    mean_interventions: float
    total_interventions: int
    total_trial_executions: int
    mean_case_ms: float
    elapsed_ms: int
    input_type_counts: dict[str, int]
    results: list[CaseResult]

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "results": [asdict(item) for item in self.results]}


def default_cases_path() -> Path:
    return Path(str(files("agent_forensics").joinpath("data/cases.json")))


RUNNER = r'''from __future__ import annotations
import json
import os
from pathlib import Path

scenario = json.loads(Path("scenario.json").read_text(encoding="utf-8"))
active = json.loads(os.environ.get("AF_INTERVENTION_JSON", "[]"))
claims = {}
for item in active:
    value = item.get("value")
    try:
        value = json.loads(value) if isinstance(value, str) else value
    except json.JSONDecodeError:
        continue
    if isinstance(value, dict):
        claims.update(value.get("claims", {}))
ok = all(claims.get(key) == expected for key, expected in scenario["expected"].items())
print(json.dumps({"case": scenario["id"], "claims": claims, "expected": scenario["expected"], "ok": ok}, sort_keys=True))
raise SystemExit(0 if ok else 1)
'''


def run_benchmark(
    cases_file: str | Path,
    *,
    output_dir: str | Path = "benchmark-results",
    trials: int = 3,
    limit: int | None = None,
    workers: int = 1,
) -> BenchmarkReport:
    cases = json.loads(Path(cases_file).read_text(encoding="utf-8"))
    if not isinstance(cases, list):
        raise ValueError("benchmark cases must be a JSON array")
    if limit is not None:
        cases = cases[:limit]
    output = Path(output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    traces = output / "traces"
    traces.mkdir(exist_ok=True)
    results: list[CaseResult] = []
    type_counts = {"context.item": 0, "agent.message": 0, "tool.call": 0}
    benchmark_start = time.monotonic()

    for raw_case in cases:
        case = _normalize_case(raw_case)
        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix=f"af-bench-{case['id']}-") as temp:
            workspace = Path(temp)
            (workspace / "scenario.json").write_text(
                json.dumps({"id": case["id"], "expected": case["expected"]}, indent=2), encoding="utf-8"
            )
            (workspace / "runner.py").write_text(RUNNER, encoding="utf-8")
            bundle = _create_case_trace(workspace, traces, case)
            report = diagnose_trace(bundle.path, trials=trials, timeout=30, workers=workers, use_cache=False)
            predicted = report.top_cause
            baseline = _heuristic_rank(case["inputs"])
            expected_type = _event_type(case["causal_type"])
            type_counts[expected_type] = type_counts.get(expected_type, 0) + 1
            results.append(
                CaseResult(
                    case_id=case["id"],
                    category=case["category"],
                    expected_cause=case["causal_id"],
                    expected_type=expected_type,
                    predicted_cause=predicted,
                    predicted_type=report.top_cause_type,
                    top1_correct=predicted == case["causal_id"] and report.top_cause_type == expected_type,
                    baseline_predicted=baseline,
                    baseline_correct=baseline == case["causal_id"],
                    interventions=report.candidates_evaluated,
                    elapsed_ms=round((time.monotonic() - started) * 1000),
                    trace_path=str(bundle.path.relative_to(output)),
                )
            )

    causal = sum(item.top1_correct for item in results) / len(results) if results else 0.0
    heuristic = sum(item.baseline_correct for item in results) / len(results) if results else 0.0
    mean_interventions = sum(item.interventions for item in results) / len(results) if results else 0.0
    report = BenchmarkReport(
        cases=len(results),
        trials_per_intervention=trials,
        workers=workers,
        causal_top1_accuracy=round(causal, 6),
        heuristic_top1_accuracy=round(heuristic, 6),
        mean_interventions=round(mean_interventions, 3),
        total_interventions=sum(item.interventions for item in results),
        total_trial_executions=sum((item.interventions + 1) * trials for item in results),
        mean_case_ms=round(sum(item.elapsed_ms for item in results) / len(results), 3) if results else 0.0,
        elapsed_ms=round((time.monotonic() - benchmark_start) * 1000),
        input_type_counts={key: value for key, value in type_counts.items() if value},
        results=results,
    )
    (output / "report.json").write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    (output / "report.md").write_text(render_markdown(report), encoding="utf-8")
    (output / "benchmark.svg").write_text(render_svg(report), encoding="utf-8")
    return report


def _create_case_trace(workspace: Path, traces: Path, case: dict[str, Any]) -> TraceBundle:
    """Create a deterministic synthetic trace without launching an agent process.

    AgentFailBench measures the causal-ranking engine against fixtures with a
    known ground-truth intervention. Real command recording/replay is covered by
    the integration suite and release smoke test; avoiding one subprocess per
    benchmark case makes CI deterministic and prevents process-accumulation
    noise from affecting the research metric.
    """
    trace_id = f"afb_{case['id']}_{time.time_ns()}"
    diagnosis_config = {
        "command": ["python3", "runner.py"],
        "context_env": "AF_CONTEXT_JSON",
        "event_env": "AF_INTERVENTION_JSON",
        "success_exit_code": 0,
        "evaluator": "claims",
        "expected_claims": case["expected"],
    }
    manifest = TraceManifest(
        trace_id=trace_id,
        name=f"benchmark:{case['id']}",
        created_at=utc_now(),
        status="failed",
        command=["python3", "runner.py"],
        cwd=str(workspace),
        exit_code=1,
        duration_ms=0,
        workspace_archived=True,
        metadata={
            "diagnosis": diagnosis_config,
            "benchmark": {"suite": "AgentFailBench", "case_id": case["id"], "synthetic": True},
        },
    )
    bundle = TraceBundle.create(traces, manifest)
    snapshot = snapshot_tree(workspace)
    bundle.artifact("workspace-before.json").write_text(
        json.dumps(snapshot, indent=2, sort_keys=True), encoding="utf-8"
    )
    bundle.artifact("workspace-after.json").write_text(
        json.dumps(snapshot, indent=2, sort_keys=True), encoding="utf-8"
    )
    bundle.artifact("workspace-diff.json").write_text("[]\n", encoding="utf-8")
    bundle.artifact("stdout.txt").write_text("", encoding="utf-8")
    bundle.artifact("stderr.txt").write_text("synthetic benchmark failure\n", encoding="utf-8")
    archive_workspace(workspace, bundle.artifact("workspace-before.tar.gz"))
    bundle.append_event(Event("trace.start", manifest.name, {"command": manifest.command, "synthetic": True}))
    bundle.append_events(_case_events(case))
    bundle.append_event(
        Event(
            "command.result",
            "runner.py",
            {"exit_code": 1, "duration_ms": 0, "timed_out": False, "synthetic": True},
        )
    )
    write_integrity_manifest(bundle.path)
    return bundle


def _case_events(case: dict[str, Any]) -> list[Event]:
    events: list[Event] = []
    for item in case["inputs"]:
        kind = item.get("type", "context")
        replacement = item.get("replacement")
        if kind == "context":
            payload: dict[str, Any] = {
                "item_id": item["id"],
                "content": json.dumps(item["content"], sort_keys=True),
                "source": item.get("source", "benchmark"),
            }
            if replacement is not None:
                payload["replacement"] = json.dumps(replacement, sort_keys=True)
            events.append(Event("context.item", item["id"], payload))
        elif kind == "message":
            payload = {
                "message_id": item["id"],
                "role": item.get("role", "system"),
                "content": json.dumps(item["content"], sort_keys=True),
                "source": item.get("source", "benchmark"),
            }
            if replacement is not None:
                payload["replacement"] = json.dumps(replacement, sort_keys=True)
            events.append(Event("agent.message", item["id"], payload))
        elif kind == "tool":
            payload = {
                "call_id": item["id"],
                "arguments": item.get("arguments", {}),
                "result": item["content"],
                "source": item.get("source", "benchmark"),
            }
            if replacement is not None:
                payload["replacement"] = replacement
            events.append(Event("tool.call", item.get("tool", "benchmark_tool"), payload))
        else:
            raise ValueError(f"unknown benchmark input type: {kind}")
    return events


def _normalize_case(raw: dict[str, Any]) -> dict[str, Any]:
    case = dict(raw)
    if "inputs" not in case and "contexts" in case:
        case["inputs"] = [{**item, "type": "context"} for item in case["contexts"]]
    required = {"id", "category", "expected", "causal_id", "inputs"}
    missing = sorted(required - set(case))
    if missing:
        raise ValueError(f"benchmark case missing fields: {missing}")
    causal = next((item for item in case["inputs"] if item.get("id") == case["causal_id"]), None)
    if causal is None:
        raise ValueError(f"causal input {case['causal_id']!r} not found in case {case['id']}")
    case["causal_type"] = causal.get("type", "context")
    return case


def _event_type(value: str) -> str:
    normalized = value.lower().replace("_", "-")
    if normalized in {"context", "context-item"}:
        return "context.item"
    if normalized in {"message", "agent-message"}:
        return "agent.message"
    if normalized in {"tool", "tool-call", "tool-result"}:
        return "tool.call"
    raise ValueError(f"unsupported benchmark input type: {value}")


def _write_instrumented_launcher(workspace: Path, case: dict[str, Any]) -> None:
    inputs = json.dumps(case["inputs"], ensure_ascii=False)
    script = f'''from __future__ import annotations
import json
import os
import subprocess
from agent_forensics.interventions import serialize_events
from agent_forensics.models import Event
from agent_forensics.sdk import context_item, message, tool_call

inputs = json.loads({inputs!r})
events = []
for item in inputs:
    kind = item.get("type", "context")
    value = item["content"]
    replacement = item.get("replacement")
    if kind == "context":
        context_item(item["id"], json.dumps(value, sort_keys=True), source=item.get("source", "benchmark"), replacement=json.dumps(replacement, sort_keys=True) if replacement is not None else None)
        events.append(Event("context.item", item["id"], {{"item_id": item["id"], "content": json.dumps(value, sort_keys=True), "source": item.get("source", "benchmark"), **({{"replacement": json.dumps(replacement, sort_keys=True)}} if replacement is not None else {{}})}}))
    elif kind == "message":
        message(item.get("role", "system"), json.dumps(value, sort_keys=True), message_id=item["id"], source=item.get("source", "benchmark"), replacement=json.dumps(replacement, sort_keys=True) if replacement is not None else None)
        events.append(Event("agent.message", item["id"], {{"message_id": item["id"], "role": item.get("role", "system"), "content": json.dumps(value, sort_keys=True), "source": item.get("source", "benchmark"), **({{"replacement": json.dumps(replacement, sort_keys=True)}} if replacement is not None else {{}})}}))
    elif kind == "tool":
        tool_call(item.get("tool", "benchmark_tool"), item.get("arguments", {{}}), value, call_id=item["id"], source=item.get("source", "benchmark"), replacement=replacement)
        events.append(Event("tool.call", item["id"], {{"call_id": item["id"], "arguments": item.get("arguments", {{}}), "result": value, "source": item.get("source", "benchmark"), **({{"replacement": replacement}} if replacement is not None else {{}})}}))
    else:
        raise ValueError(f"unknown input type: {{kind}}")
env = os.environ.copy()
env["AF_INTERVENTION_JSON"] = json.dumps(serialize_events(events))
env["AF_CONTEXT_JSON"] = json.dumps([{{"item_id": item["id"], "content": json.dumps(item["content"], sort_keys=True), "source": item.get("source", "benchmark")}} for item in inputs if item.get("type", "context") == "context"])
raise SystemExit(subprocess.run(["python3", "runner.py"], env=env).returncode)
'''
    (workspace / "launch.py").write_text(script, encoding="utf-8")


def _heuristic_rank(inputs: list[dict[str, Any]]) -> str | None:
    suspicious = ("stale", "deprecated", "wrong", "obsolete", "legacy", "untrusted", "cached")
    ranked: list[tuple[int, int, str]] = []
    for index, item in enumerate(inputs):
        text = json.dumps(item, ensure_ascii=False).lower()
        score = sum(word in text for word in suspicious)
        ranked.append((score, index, item["id"]))
    ranked.sort(reverse=True)
    return ranked[0][2] if ranked else None


def render_markdown(report: BenchmarkReport) -> str:
    rows = [
        "# AgentFailBench v1 Results",
        "",
        f"- Cases: **{report.cases}**",
        f"- Trials per intervention: **{report.trials_per_intervention}**",
        f"- Diagnosis workers: **{report.workers}**",
        f"- Counterfactual top-1 accuracy: **{report.causal_top1_accuracy:.1%}**",
        f"- Log-only heuristic top-1 accuracy: **{report.heuristic_top1_accuracy:.1%}**",
        f"- Mean interventions evaluated: **{report.mean_interventions:.1f}**",
        f"- Total interventions: **{report.total_interventions}**",
        f"- Total trial executions (including baselines): **{report.total_trial_executions}**",
        f"- Mean case runtime: **{report.mean_case_ms:.1f} ms**",
        f"- Input types: **{json.dumps(report.input_type_counts, sort_keys=True)}**",
        f"- Total runtime: **{report.elapsed_ms} ms**",
        "",
        "| Case | Category | Type | Expected | Predicted | Correct | Heuristic |",
        "|---|---|---|---|---|---:|---|",
    ]
    for item in report.results:
        rows.append(
            f"| `{item.case_id}` | {item.category} | `{item.expected_type}` | `{item.expected_cause}` | `{item.predicted_cause}` | {'✅' if item.top1_correct else '❌'} | `{item.baseline_predicted}` |"
        )
    rows.extend(
        [
            "",
            "> Synthetic controlled benchmark across context, agent-message and tool-result failures. It validates intervention mechanics; it is not a claim of arbitrary real-world LLM-agent accuracy.",
            "",
        ]
    )
    return "\n".join(rows)


def render_svg(report: BenchmarkReport) -> str:
    causal = round(report.causal_top1_accuracy * 100, 1)
    baseline = round(report.heuristic_top1_accuracy * 100, 1)
    causal_h = causal * 2.4
    baseline_h = baseline * 2.4
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="430" viewBox="0 0 900 430" role="img" aria-label="AgentFailBench comparison">
<defs><linearGradient id="bg" x1="0" x2="1"><stop stop-color="#07111f"/><stop offset="1" stop-color="#10213a"/></linearGradient><linearGradient id="purple" x1="0" y1="1" x2="0" y2="0"><stop stop-color="#6545e8"/><stop offset="1" stop-color="#a88cff"/></linearGradient></defs>
<rect width="900" height="430" rx="24" fill="url(#bg)"/><text x="48" y="58" fill="#f4f7fb" font-family="system-ui" font-size="28" font-weight="700">AgentFailBench v1</text><text x="48" y="88" fill="#9db0c5" font-family="system-ui" font-size="15">{report.cases} controlled cases · {report.trials_per_intervention} trials/intervention · {report.total_trial_executions} executions</text>
<line x1="100" y1="350" x2="820" y2="350" stroke="#36506c"/><line x1="100" y1="110" x2="100" y2="350" stroke="#36506c"/>
<rect x="250" y="{350-causal_h}" width="170" height="{causal_h}" rx="12" fill="url(#purple)"/><rect x="530" y="{350-baseline_h}" width="170" height="{baseline_h}" rx="12" fill="#687386"/>
<text x="335" y="{335-causal_h}" text-anchor="middle" fill="#ffffff" font-family="system-ui" font-size="24" font-weight="700">{causal}%</text><text x="615" y="{335-baseline_h}" text-anchor="middle" fill="#ffffff" font-family="system-ui" font-size="24" font-weight="700">{baseline}%</text>
<text x="335" y="382" text-anchor="middle" fill="#d8e0ea" font-family="system-ui" font-size="16">Counterfactual</text><text x="615" y="382" text-anchor="middle" fill="#d8e0ea" font-family="system-ui" font-size="16">Log heuristic</text><text x="450" y="415" text-anchor="middle" fill="#54d6c8" font-family="system-ui" font-size="14">Synthetic controlled benchmark — not arbitrary production accuracy</text></svg>'''
