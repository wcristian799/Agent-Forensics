#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PIP_DISABLE_PIP_VERSION_CHECK=1

stage() { printf '\n==> %s\n' "$1"; }
run() { timeout "${AF_VERIFY_TIMEOUT:-120}" "$@"; }

WHEEL="${1:-dist/agent_forensics-1.1.0-py3-none-any.whl}"
test -f "$WHEEL"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

stage "Clean wheel installation"
run python3 -m venv "$TMP/venv"
run "$TMP/venv/bin/python" -m pip install --no-index --force-reinstall --no-deps "$WHEEL" >/dev/null
run "$TMP/venv/bin/af" --version
run "$TMP/venv/bin/af" doctor --store "$TMP/store" --json >/dev/null
run "$TMP/venv/bin/af" integrations status --json >/dev/null
run "$TMP/venv/bin/af" benchmark --output "$TMP/bench" --trials 1 --limit 3 >/dev/null
run "$TMP/venv/bin/af" demo --output "$TMP/demo" --trials 1 --workers 1 --json >/dev/null

printf '\nAgent Forensics clean-wheel smoke completed.\n'
