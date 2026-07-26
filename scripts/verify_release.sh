#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
export PIP_DISABLE_PIP_VERSION_CHECK=1

stage() { printf '\n==> %s\n' "$1"; }
run() { timeout "${AF_VERIFY_TIMEOUT:-120}" "$@"; }

stage "Compile, tests and coverage"
rm -rf build dist benchmark-results .coverage
run python3 -m compileall -q src tests
run python3 -m coverage run --source=agent_forensics -m pytest -q
run python3 -m coverage report --fail-under=75

stage "Reproducible causal benchmark"
run python3 -m agent_forensics.cli benchmark \
  --cases benchmarks/cases.json \
  --output benchmark-results \
  --trials 3 --workers 4

stage "Build wheel"
run python3 -m pip wheel . -w dist --no-deps --no-build-isolation

printf '\nAgent Forensics 1.1.0 release verification completed.\n'
