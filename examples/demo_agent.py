"""Deterministic demo agent with a deliberately poisoned context item.

The task is to choose the current refund endpoint. The final context item is stale,
so a naive last-write-wins agent fails. Agent Forensics should identify
`ctx-stale-api-cache` as the causal item by removing/replacing it during replay.
"""
from __future__ import annotations

import json
import os

from agent_forensics.sdk import context_item, decision, tool_call

DEFAULT_CONTEXT = [
    {
        "item_id": "ctx-repository-contract",
        "content": json.dumps({"claims": {"endpoint": "/v2/refunds"}, "note": "Current checked-in contract"}, sort_keys=True),
        "source": "repository",
    },
    {
        "item_id": "ctx-observability",
        "content": json.dumps({"claims": {"timeout_ms": 8000}, "note": "Unrelated operational constraint"}, sort_keys=True),
        "source": "config",
    },
    {
        "item_id": "ctx-stale-api-cache",
        "content": json.dumps({"claims": {"endpoint": "/v1/refund"}, "note": "Cached response from old gateway"}, sort_keys=True),
        "source": "tool-cache",
    },
]

if "AF_CONTEXT_JSON" in os.environ:
    contexts = json.loads(os.environ["AF_CONTEXT_JSON"])
else:
    contexts = DEFAULT_CONTEXT
    context_item(
        "ctx-repository-contract",
        DEFAULT_CONTEXT[0]["content"],
        source="repository",
    )
    context_item(
        "ctx-observability",
        DEFAULT_CONTEXT[1]["content"],
        source="config",
    )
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
