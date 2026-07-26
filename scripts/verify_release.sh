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
run python3 -m coverage run --source=agent_forensics -m unittest discover -s tests -v
run python3 -m coverage report --fail-under=75

stage "Reproducible causal benchmark"
run python3 -m agent_forensics.cli benchmark \
  --cases benchmarks/cases.json \
  --output benchmark-results \
  --trials 3 --workers 4

stage "Build wheel and inspect runtime"
run python3 -m pip wheel . -w dist --no-deps --no-build-isolation
run python3 -m agent_forensics.cli --version
run python3 -m agent_forensics.cli doctor --store /tmp/agent-forensics-doctor --json >/dev/null

stage "Trace lifecycle smoke test"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/workspace"
printf "print('release-smoke')\n" > "$TMP/workspace/run.py"
run python3 -m agent_forensics.cli record --cwd "$TMP/workspace" --store "$TMP/traces" -- python3 run.py >/dev/null
TRACE="$(find "$TMP/traces" -mindepth 1 -maxdepth 1 -type d | head -1)"
run python3 -m agent_forensics.cli validate "$TRACE" --strict >/dev/null
run python3 -m agent_forensics.cli verify "$TRACE" >/dev/null
run python3 -m agent_forensics.cli replay "$TRACE" >/dev/null
run python3 -m agent_forensics.cli pack "$TRACE" --output "$TMP/trace.aftrace" >/dev/null

stage "Security smoke test"
run python3 -m agent_forensics.cli security sign "$TMP/trace.aftrace" --secret test-secret >/dev/null
run python3 -m agent_forensics.cli security verify-signature "$TMP/trace.aftrace" "$TMP/trace.aftrace.sig.json" --secret test-secret >/dev/null
run python3 -m agent_forensics.cli security encrypt "$TMP/trace.aftrace" --output "$TMP/trace.aftrace.enc" --passphrase test-passphrase >/dev/null
run python3 -m agent_forensics.cli security decrypt "$TMP/trace.aftrace.enc" --output "$TMP/decrypted.aftrace" --passphrase test-passphrase >/dev/null
cmp "$TMP/trace.aftrace" "$TMP/decrypted.aftrace"
run python3 -m agent_forensics.cli unpack "$TMP/trace.aftrace" --store "$TMP/imported" >/dev/null
IMPORTED="$(find "$TMP/imported" -mindepth 1 -maxdepth 1 -type d | head -1)"
run python3 -m agent_forensics.cli verify "$IMPORTED" --strict-untracked >/dev/null
run python3 -m agent_forensics.cli cache stats --root "$TMP/cache" >/dev/null

stage "Clean wheel installation"
printf "  creating virtualenv\n"
run python3 -m venv "$TMP/venv"
printf "  installing local wheel\n"
run "$TMP/venv/bin/python" -m pip install --no-index --force-reinstall --no-deps dist/agent_forensics-1.0.0-py3-none-any.whl >/dev/null
test -x "$TMP/venv/bin/af"
run "$TMP/venv/bin/af" --version
run "$TMP/venv/bin/af" doctor --store "$TMP/clean-store" --json >/dev/null
run "$TMP/venv/bin/af" benchmark --output "$TMP/clean-bench" --trials 1 --limit 3 >/dev/null

printf '\nAgent Forensics 1.0.0 release verification completed.\n'
