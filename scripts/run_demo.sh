#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

STORE="${1:-/tmp/agent-forensics-demo-traces}"
rm -rf "$STORE"
mkdir -p "$STORE"

set +e
af record \
  --name poisoned-context-demo \
  --cwd examples \
  --store "$STORE" \
  --diagnosis-config examples/diagnosis.json \
  -- python3 demo_agent.py
record_status=$?
set -e

trace="$(find "$STORE" -mindepth 1 -maxdepth 1 -type d | sort | tail -n 1)"
if [[ -z "$trace" ]]; then
  echo "No trace was created" >&2
  exit 2
fi

echo "The demo failure exit code was $record_status. Diagnosing $trace"
af replay "$trace"
af diagnose "$trace" --trials 3 --workers 4
