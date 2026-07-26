#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

stage() { printf '\n==> %s\n' "$1"; }
run() { timeout "${AF_VERIFY_TIMEOUT:-120}" "$@"; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

stage "Trace lifecycle"
mkdir -p "$TMP/workspace"
printf "print('runtime-smoke')\n" > "$TMP/workspace/run.py"
run python3 -m agent_forensics.cli record --cwd "$TMP/workspace" --store "$TMP/traces" -- python3 run.py >/dev/null
TRACE="$(find "$TMP/traces" -mindepth 1 -maxdepth 1 -type d -print -quit)"
run python3 -m agent_forensics.cli validate "$TRACE" --strict >/dev/null
run python3 -m agent_forensics.cli verify "$TRACE" >/dev/null
run python3 -m agent_forensics.cli replay "$TRACE" >/dev/null
run python3 -m agent_forensics.cli pack "$TRACE" --output "$TMP/trace.aftrace" >/dev/null
run python3 -m agent_forensics.cli unpack "$TMP/trace.aftrace" --store "$TMP/imported" >/dev/null
IMPORTED="$(find "$TMP/imported" -mindepth 1 -maxdepth 1 -type d -print -quit)"
run python3 -m agent_forensics.cli verify "$IMPORTED" --strict-untracked >/dev/null

stage "Security lifecycle"
run python3 -m agent_forensics.cli security sign "$TMP/trace.aftrace" --secret test-secret >/dev/null
run python3 -m agent_forensics.cli security verify-signature "$TMP/trace.aftrace" "$TMP/trace.aftrace.sig.json" --secret test-secret >/dev/null
run python3 -m agent_forensics.cli security encrypt "$TMP/trace.aftrace" --output "$TMP/trace.aftrace.enc" --passphrase test-passphrase >/dev/null
run python3 -m agent_forensics.cli security decrypt "$TMP/trace.aftrace.enc" --output "$TMP/decrypted.aftrace" --passphrase test-passphrase >/dev/null
cmp "$TMP/trace.aftrace" "$TMP/decrypted.aftrace"

stage "Real subprocess causal demo"
run python3 -m agent_forensics.cli demo --output "$TMP/demo" --trials 1 --workers 1 --json >/dev/null

printf '\nAgent Forensics runtime smoke completed.\n'
