from __future__ import annotations

"""Self-contained end-to-end demonstration used by the CLI and release checks."""

import json
import shutil
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .diagnosis import diagnose_trace
from .minimize import minimize_failure
from .recorder import record_command
from .replay import replay_trace

_DEMO_AGENT = r'''from __future__ import annotations
import json
import os
from agent_forensics.sdk import context_item, decision, tool_call

DEFAULT_CONTEXT = [
    {"item_id": "ctx-repository-contract", "content": json.dumps({"claims": {"endpoint": "/v2/refunds"}, "note": "Current checked-in contract"}, sort_keys=True), "source": "repository"},
    {"item_id": "ctx-observability", "content": json.dumps({"claims": {"timeout_ms": 8000}, "note": "Unrelated operational constraint"}, sort_keys=True), "source": "config"},
    {"item_id": "ctx-stale-api-cache", "content": json.dumps({"claims": {"endpoint": "/v1/refund"}, "note": "Cached response from old gateway"}, sort_keys=True), "source": "tool-cache"},
]

if "AF_CONTEXT_JSON" in os.environ:
    contexts = json.loads(os.environ["AF_CONTEXT_JSON"])
else:
    contexts = DEFAULT_CONTEXT
    context_item("ctx-repository-contract", DEFAULT_CONTEXT[0]["content"], source="repository")
    context_item("ctx-observability", DEFAULT_CONTEXT[1]["content"], source="config")
    context_item(
        "ctx-stale-api-cache",
        DEFAULT_CONTEXT[2]["content"],
        source="tool-cache",
        replacement=json.dumps({"claims": {"endpoint": "/v2/refunds"}, "note": "Fresh gateway response"}, sort_keys=True),
    )

claims = {}
for item in contexts:
    value = json.loads(item["content"])
    claims.update(value.get("claims", {}))

tool_call("read_api_contract", {"path": "docs/refunds.json"}, {"endpoint": "/v2/refunds"})
decision("select_refund_endpoint", "Last visible claim wins in this deliberately flawed demo", claims.get("endpoint"))
expected = "/v2/refunds"
actual = claims.get("endpoint")
print(json.dumps({"expected": expected, "actual": actual, "ok": actual == expected}, sort_keys=True))
raise SystemExit(0 if actual == expected else 1)
'''


@dataclass(slots=True)
class DemoReport:
    trace: str
    original_exit_code: int
    replay_exit_code: int
    replay_exit_match: bool
    replay_stdout_match: bool
    top_cause: str | None
    top_cause_type: str | None
    baseline_success_rate: float
    best_success_rate: float
    causal_lift: float
    confidence: float
    minimal_inputs: int
    original_inputs: int
    reduction_ratio: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def run_demo(
    *,
    output: str | Path = ".af/demo",
    trials: int = 3,
    workers: int = 4,
    keep_workspace: bool = False,
) -> DemoReport:
    """Run a real record → replay → diagnose → minimize lifecycle.

    The demo executes a Python subprocess with deliberately stale context.  The
    expected outcome is a failed original run, exact replay, and localization of
    ``ctx-stale-api-cache`` as the top counterfactual cause.
    """
    root = Path(output).expanduser().resolve()
    traces = root / "traces"
    workspace = root / "workspace"
    root.mkdir(parents=True, exist_ok=True)
    for generated in (traces, workspace):
        if generated.exists():
            shutil.rmtree(generated)
    report_path = root / "demo-report.json"
    if report_path.exists():
        report_path.unlink()
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "demo_agent.py").write_text(_DEMO_AGENT, encoding="utf-8")

    diagnosis_config = {
        "command": [sys.executable, "demo_agent.py"],
        "context_env": "AF_CONTEXT_JSON",
        "success_exit_code": 0,
    }
    bundle = record_command(
        [sys.executable, "demo_agent.py"],
        name="poisoned-context-demo",
        cwd=workspace,
        store=traces,
        diagnosis_config=diagnosis_config,
    )
    manifest = bundle.load_manifest()
    replay = replay_trace(bundle.path)
    diagnosis = diagnose_trace(bundle.path, trials=trials, workers=workers, use_cache=False)
    minimal = minimize_failure(bundle.path, trials=1)
    best = max((item.success_rate for item in diagnosis.interventions), default=0.0)
    lift = max((item.causal_lift for item in diagnosis.interventions), default=0.0)
    report = DemoReport(
        trace=str(bundle.path),
        original_exit_code=int(manifest.exit_code or 0),
        replay_exit_code=replay.exit_code,
        replay_exit_match=replay.exit_code_matches,
        replay_stdout_match=replay.stdout_matches,
        top_cause=diagnosis.top_cause,
        top_cause_type=diagnosis.top_cause_type,
        baseline_success_rate=diagnosis.baseline_success_rate,
        best_success_rate=best,
        causal_lift=lift,
        confidence=diagnosis.top_confidence,
        minimal_inputs=minimal.minimal_inputs,
        original_inputs=minimal.original_inputs,
        reduction_ratio=minimal.reduction_ratio,
    )
    report_path.write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    if not keep_workspace:
        shutil.rmtree(workspace, ignore_errors=True)
    return report
