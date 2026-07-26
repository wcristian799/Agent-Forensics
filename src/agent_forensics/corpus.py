from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import quote
from urllib.request import urlopen

from .diagnosis import diagnose_trace


@dataclass(slots=True)
class CorpusCase:
    instance_id: str
    repository: str
    problem_statement: str
    base_commit: str
    patch: str = ""
    test_patch: str = ""
    fail_to_pass: list[str] = field(default_factory=list)
    pass_to_pass: list[str] = field(default_factory=list)
    source: str = "custom"
    trace_path: str | None = None
    expected_cause: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CorpusEvaluation:
    cases: int
    evaluable_traces: int
    top1_correct: int
    top1_accuracy: float
    results: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def import_swebench(
    source: str | Path,
    destination: str | Path,
    *,
    limit: int | None = None,
) -> list[CorpusCase]:
    """Convert SWE-bench JSON/JSONL or Dataset Viewer row exports.

    The official dataset is not vendored because the full corpus and execution
    images are independently maintained.  This bridge preserves the gold patch,
    test metadata and base commit needed to create real AgentFailBench traces.
    """
    values = _read_values(source)
    cases: list[CorpusCase] = []
    for value in values[:limit]:
        row = value.get("row", value) if isinstance(value, dict) else value
        if not isinstance(row, dict):
            continue
        case = CorpusCase(
            instance_id=str(row.get("instance_id", "")),
            repository=str(row.get("repo", row.get("repository", ""))),
            problem_statement=str(row.get("problem_statement", "")),
            base_commit=str(row.get("base_commit", "")),
            patch=str(row.get("patch", "")),
            test_patch=str(row.get("test_patch", "")),
            fail_to_pass=_json_list(row.get("FAIL_TO_PASS", row.get("fail_to_pass", []))),
            pass_to_pass=_json_list(row.get("PASS_TO_PASS", row.get("pass_to_pass", []))),
            source="SWE-bench",
            metadata={
                key: row[key]
                for key in ("created_at", "version", "environment_setup_commit", "hints_text")
                if key in row
            },
        )
        validate_case(case)
        cases.append(case)
    write_corpus(cases, destination)
    return cases


def fetch_swebench_rows(
    destination: str | Path,
    *,
    dataset: str = "SWE-bench/SWE-bench_Lite",
    split: str = "test",
    offset: int = 0,
    length: int = 100,
) -> Path:
    """Download a slice through the public Hugging Face Dataset Viewer API."""
    if length < 1 or length > 100:
        raise ValueError("length must be between 1 and 100")
    url = (
        "https://datasets-server.huggingface.co/rows?"
        f"dataset={quote(dataset, safe='')}&config=default&split={quote(split)}&offset={offset}&length={length}"
    )
    with urlopen(url, timeout=60) as response:
        value = json.load(response)
    output = Path(destination)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    return output


def validate_case(case: CorpusCase) -> None:
    missing = [
        name
        for name, value in (
            ("instance_id", case.instance_id),
            ("repository", case.repository),
            ("problem_statement", case.problem_statement),
            ("base_commit", case.base_commit),
        )
        if not value
    ]
    if missing:
        raise ValueError(f"Corpus case is missing required fields: {', '.join(missing)}")


def validate_corpus(path: str | Path) -> list[CorpusCase]:
    cases = read_corpus(path)
    ids: set[str] = set()
    for case in cases:
        validate_case(case)
        if case.instance_id in ids:
            raise ValueError(f"Duplicate instance_id: {case.instance_id}")
        ids.add(case.instance_id)
    return cases


def evaluate_trace_corpus(path: str | Path, *, trials: int = 3, timeout: float = 120) -> CorpusEvaluation:
    cases = validate_corpus(path)
    results: list[dict[str, Any]] = []
    correct = 0
    evaluable = 0
    root = Path(path).resolve().parent
    for case in cases:
        if not case.trace_path or not case.expected_cause:
            results.append({"instance_id": case.instance_id, "status": "metadata-only"})
            continue
        trace = Path(case.trace_path)
        if not trace.is_absolute():
            trace = root / trace
        report = diagnose_trace(trace, trials=trials, timeout=timeout)
        matched = report.top_cause == case.expected_cause
        correct += int(matched)
        evaluable += 1
        results.append(
            {
                "instance_id": case.instance_id,
                "status": "evaluated",
                "expected_cause": case.expected_cause,
                "predicted_cause": report.top_cause,
                "correct": matched,
            }
        )
    return CorpusEvaluation(
        cases=len(cases),
        evaluable_traces=evaluable,
        top1_correct=correct,
        top1_accuracy=round(correct / evaluable, 6) if evaluable else 0.0,
        results=results,
    )


def read_corpus(path: str | Path) -> list[CorpusCase]:
    values = _read_values(path)
    return [CorpusCase(**value) for value in values if isinstance(value, dict)]


def write_corpus(cases: Iterable[CorpusCase], path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for case in cases:
            handle.write(json.dumps(case.to_dict(), ensure_ascii=False, sort_keys=True) + "\n")
    return output


def _read_values(source: str | Path) -> list[Any]:
    path = Path(source)
    text = path.read_text(encoding="utf-8")
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    if isinstance(value, list):
        return value
    if isinstance(value, dict) and isinstance(value.get("rows"), list):
        return value["rows"]
    if isinstance(value, dict):
        return [value]
    raise ValueError("Unsupported corpus input")


def _json_list(value: Any) -> list[str]:
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return [value] if value else []
        return [str(item) for item in parsed] if isinstance(parsed, list) else []
    return [str(item) for item in value] if isinstance(value, list) else []
