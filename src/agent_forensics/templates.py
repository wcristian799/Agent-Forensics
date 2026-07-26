from __future__ import annotations

from pathlib import Path

ADAPTERS = ("langgraph", "ag2", "autogen", "crewai", "openai-agents", "mcp", "custom")
INTEGRATIONS = ("github", "gitlab", "slack", "webhook", "ci-summary", "otel", "s3/minio", "postgres")

SDK_EXAMPLE = '''from agent_forensics.sdk import context_item, decision, instrument_agent, instrument_tool, message, span, tool_call

with span("ticket-implementation", {"ticket": "PAY-312"}):
    context_item(
        "ctx-api-contract",
        '{"claims":{"endpoint":"/v2/refunds"}}',
        source="repository",
    )
    message("user", "Implement safe retries", message_id="ticket")
    tool_call(
        "read_config",
        {"path": "src/retry.json"},
        {"claims": {"timeout": 5}},
        call_id="read-retry-config",
        replacement={"claims": {"timeout": 30}},
    )
    decision("select_timeout", "Observed configuration", 5)
'''


def write_sdk_example(output: str | Path) -> Path:
    path = Path(output).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(path)
    path.write_text(SDK_EXAMPLE, encoding="utf-8")
    return path
