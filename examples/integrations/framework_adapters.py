"""Framework-neutral examples for all built-in Agent Forensics adapters.

Run under ``af record -- python examples/integrations/framework_adapters.py``.
No agent framework package is required for this demonstration.
"""

from agent_forensics.adapters import (
    AG2Adapter,
    CrewAIAdapter,
    LangGraphAdapter,
    MCPClientAdapter,
    OpenAIAgentsAdapter,
)


def exercise(adapter):
    adapter.on_run_start(ticket="PAY-312")
    adapter.on_context("contract", {"endpoint": "/v2/refunds"}, source="repository")
    adapter.on_message("user", "Implement retry handling", message_id="ticket")
    adapter.on_tool_result(
        "read_config",
        {"path": "retry.json"},
        {"timeout": 5},
        call_id="retry-config",
        replacement={"timeout": 30},
    )
    adapter.on_decision("select_timeout", "last visible tool result", 5)
    adapter.on_run_end({"status": "failed"}, ok=False)


for current in (
    LangGraphAdapter(),
    AG2Adapter(),
    CrewAIAdapter(),
    OpenAIAgentsAdapter(),
    MCPClientAdapter(),
):
    exercise(current)

print("adapter events emitted")
