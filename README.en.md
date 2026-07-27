# Agent Forensics 1.1

**Causal debugging, deterministic replay and observability for software-engineering agents.**

The complete Portuguese README is available in [`README.md`](README.md). This English guide covers the public interface and integration surface.

## What it does

Agent Forensics records a failing agent execution, freezes workspace/network evidence, replays it, and runs counterfactual interventions over context items, messages and tool results. It ranks interventions by observed success lift instead of asking another LLM to speculate from logs.

## 1.1 feature set

- context/message/tool-result removal and replacement;
- repeated parallel trials, diagnosis cache and `ddmin`;
- local or hardened Docker replay;
- HTTP record/replay proxy and structured redaction;
- Python SDK, sync/async decorators and framework adapters;
- web dashboard, trace explorer, REST API v1 and OpenAPI 3.1;
- SHA-256 integrity, safe `.aftrace`, optional AES-GCM, HMAC signatures, hash-chained audit and retention purge;
- GitHub, GitLab, Slack, generic webhook, CI summary, OTLP, S3/MinIO and PostgreSQL;
- content-addressed incremental workspace snapshots;
- controlled AgentFailBench and SWE-bench trace bridge.

## Install

```bash
git clone https://github.com/wcristian799/Agent-Forensics.git
cd Agent-Forensics
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
af doctor
```

Optional extras:

```bash
pip install '.[s3]'
pip install '.[postgres]'
pip install '.[crypto]'
```

## Five-minute workflow

```bash
af demo

# Or instrument your own command
af record --cwd examples --store examples/.af/traces \
  --diagnosis-config examples/diagnosis.json -- python3 demo_agent.py

af replay examples/.af/traces/<trace-id>
af diagnose examples/.af/traces/<trace-id> --trials 3 --workers 4
af minimize examples/.af/traces/<trace-id>
af server --store examples/.af/traces
```

## Verified release results

- 63 automated tests passing;
- 77% statement coverage;
- AgentFailBench: 12/12 counterfactual top-1 versus 6/12 log heuristic;
- 12 controlled cases, 48 interventions and 180 trial executions;
- clean-wheel install, built-in real-subprocess demo, integration readiness matrix and record/replay/pack/unpack smoke tests.

The benchmark is synthetic and controlled; it does not claim universal 100% production accuracy.

Release checks are split so subprocess replay, coverage, and clean-wheel validation run independently:

```bash
./scripts/runtime_smoke.sh
./scripts/verify_release.sh
./scripts/wheel_smoke.sh
```

For SDK, integrations, security, API and detailed examples, see the complete [`README.md`](README.md) and [`docs/`](docs/).

## Author and maintainer

**Wellington Cristian**, publicly known as **wcristian799**, is the creator, principal author and lead maintainer of Agent Forensics.

- GitHub: [@wcristian799](https://github.com/wcristian799)
- LinkedIn: [Wellington Cristian](https://www.linkedin.com/in/wellington-cristian-b3b7b3b2/)

Authorship and governance documents:

- [`AUTHORS.md`](AUTHORS.md)
- [`NOTICE`](NOTICE)
- [`CITATION.cff`](CITATION.cff)
- [`docs/GOVERNANCE.md`](docs/GOVERNANCE.md)

## License

Apache-2.0.
