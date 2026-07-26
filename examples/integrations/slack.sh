#!/usr/bin/env bash
set -euo pipefail
TRACE="${1:?usage: slack.sh TRACE}"
af integrations slack "$TRACE"
