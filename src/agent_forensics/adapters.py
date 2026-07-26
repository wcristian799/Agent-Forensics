from __future__ import annotations

"""Zero-dependency adapters for popular agent frameworks.

The adapters intentionally use duck typing so Agent Forensics does not force a
framework dependency into production applications.  They expose callback methods
matching the common lifecycle concepts of LangGraph, AG2/AutoGen, CrewAI, the
OpenAI Agents SDK and MCP clients.
"""

from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator, Mapping
from uuid import uuid4

from .sdk import context_item, decision, emit, message, span, tool_call


@dataclass(slots=True)
class AdapterSession:
    framework: str
    run_id: str = field(default_factory=lambda: uuid4().hex)
    metadata: dict[str, Any] = field(default_factory=dict)

    def start(self) -> str:
        return emit("adapter.run.start", self.framework, {"run_id": self.run_id, "metadata": self.metadata})

    def end(self, *, ok: bool = True, result: Any = None) -> str:
        return emit("adapter.run.end", self.framework, {"run_id": self.run_id, "ok": ok, "result": result})


class BaseAdapter:
    framework = "generic"

    def __init__(self, *, run_id: str | None = None, metadata: Mapping[str, Any] | None = None):
        self.session = AdapterSession(self.framework, run_id or uuid4().hex, dict(metadata or {}))

    def on_run_start(self, **metadata: Any) -> str:
        self.session.metadata.update(metadata)
        return self.session.start()

    def on_run_end(self, result: Any = None, *, ok: bool = True) -> str:
        return self.session.end(ok=ok, result=result)

    def on_context(self, item_id: str, content: Any, *, source: str | None = None, replacement: Any = None, **metadata: Any) -> str:
        return context_item(
            item_id,
            _stringify(content),
            source=source or self.framework,
            replacement=_stringify(replacement) if replacement is not None else None,
            metadata={"framework": self.framework, **metadata},
        )

    def on_message(self, role: str, content: Any, *, message_id: str | None = None, replacement: Any = None, **metadata: Any) -> str:
        return message(
            role,
            content,
            message_id=message_id,
            source=self.framework,
            replacement=replacement,
            metadata={"framework": self.framework, **metadata},
        )

    def on_tool_call(self, name: str, arguments: Mapping[str, Any], *, call_id: str | None = None, **metadata: Any) -> str:
        return emit(
            "tool.start",
            name,
            {
                "call_id": call_id or f"tool-{uuid4().hex[:12]}",
                "arguments": dict(arguments),
                "metadata": {"framework": self.framework, **metadata},
            },
        )

    def on_tool_result(
        self,
        name: str,
        arguments: Mapping[str, Any],
        result: Any,
        *,
        call_id: str | None = None,
        ok: bool = True,
        replacement: Any = None,
        **metadata: Any,
    ) -> str:
        return tool_call(
            name,
            dict(arguments),
            result,
            call_id=call_id,
            ok=ok,
            replacement=replacement,
            metadata={"framework": self.framework, **metadata},
        )

    def on_decision(self, name: str, rationale: str, choice: Any) -> str:
        return decision(name, rationale, choice)

    @contextmanager
    def node(self, name: str, **metadata: Any) -> Iterator[str]:
        with span(f"{self.framework}.node:{name}", metadata) as span_id:
            yield span_id

    def wrap_tool(self, name: str, fn: Callable[..., Any], *, replacement: Any = None) -> Callable[..., Any]:
        """Wrap a tool without importing the target framework."""

        def wrapped(*args: Any, **kwargs: Any) -> Any:
            call_id = f"tool-{uuid4().hex[:12]}"
            arguments = {"args": list(args), "kwargs": kwargs}
            self.on_tool_call(name, arguments, call_id=call_id)
            try:
                result = fn(*args, **kwargs)
            except Exception as exc:
                self.on_tool_result(name, arguments, {"error": repr(exc)}, call_id=call_id, ok=False)
                raise
            self.on_tool_result(name, arguments, result, call_id=call_id, replacement=replacement)
            return result

        return wrapped

    def wrap_async_tool(self, name: str, fn: Callable[..., Any], *, replacement: Any = None) -> Callable[..., Any]:
        """Wrap an asynchronous tool without importing the target framework."""
        async def wrapped(*args: Any, **kwargs: Any) -> Any:
            call_id = f"tool-{uuid4().hex[:12]}"
            arguments = {"args": list(args), "kwargs": kwargs}
            self.on_tool_call(name, arguments, call_id=call_id)
            try:
                result = await fn(*args, **kwargs)
            except Exception as exc:
                self.on_tool_result(name, arguments, {"error": repr(exc)}, call_id=call_id, ok=False)
                raise
            self.on_tool_result(name, arguments, result, call_id=call_id, replacement=replacement)
            return result
        return wrapped


class LangGraphAdapter(BaseAdapter):
    framework = "langgraph"

    def on_chain_start(self, serialized: Mapping[str, Any] | None, inputs: Mapping[str, Any], *, run_id: Any = None, **kwargs: Any) -> str:
        return self.on_run_start(serialized=dict(serialized or {}), inputs=dict(inputs), external_run_id=str(run_id or ""), **kwargs)

    def on_chain_end(self, outputs: Any, **_: Any) -> str:
        return self.on_run_end(outputs)

    def on_llm_start(self, serialized: Mapping[str, Any] | None, prompts: list[str], **kwargs: Any) -> str:
        for index, prompt in enumerate(prompts):
            self.on_message("user", prompt, message_id=f"langgraph-prompt-{index}", **kwargs)
        return emit("llm.start", "langgraph", {"serialized": dict(serialized or {}), "prompt_count": len(prompts)})


class AG2Adapter(BaseAdapter):
    framework = "ag2"

    def record_agent_message(self, sender: str, recipient: str, content: Any, *, message_id: str | None = None, replacement: Any = None) -> str:
        return self.on_message(sender, content, message_id=message_id, replacement=replacement, recipient=recipient)


class CrewAIAdapter(BaseAdapter):
    framework = "crewai"

    def on_task_start(self, task: Any, *, agent: Any = None) -> str:
        return emit("task.start", str(getattr(task, "description", task)), {"agent": str(agent) if agent is not None else None})

    def on_task_end(self, task: Any, output: Any) -> str:
        return emit("task.end", str(getattr(task, "description", task)), {"output": output})


class OpenAIAgentsAdapter(BaseAdapter):
    framework = "openai-agents"

    def on_agent_start(self, agent_name: str, input_value: Any) -> str:
        self.on_message("user", input_value, source="openai-agents")
        return emit("agent.start", agent_name, {"input": input_value})

    def on_agent_end(self, agent_name: str, output: Any) -> str:
        return emit("agent.end", agent_name, {"output": output})


class MCPClientAdapter(BaseAdapter):
    framework = "mcp"

    def record_list_tools(self, tools: Any) -> str:
        return context_item("mcp-tools", _stringify(tools), source="mcp.list_tools")

    def record_call_tool(self, name: str, arguments: Mapping[str, Any], result: Any, *, call_id: str | None = None, replacement: Any = None, ok: bool = True) -> str:
        return self.on_tool_result(name, arguments, result, call_id=call_id, replacement=replacement, ok=ok, protocol="mcp")


def get_adapter(name: str, **kwargs: Any) -> BaseAdapter:
    normalized = name.strip().lower().replace("_", "-")
    adapters: dict[str, type[BaseAdapter]] = {
        "generic": BaseAdapter,
        "langgraph": LangGraphAdapter,
        "autogen": AG2Adapter,
        "ag2": AG2Adapter,
        "crewai": CrewAIAdapter,
        "openai-agents": OpenAIAgentsAdapter,
        "openai-agents-sdk": OpenAIAgentsAdapter,
        "mcp": MCPClientAdapter,
    }
    try:
        return adapters[normalized](**kwargs)
    except KeyError as exc:
        raise ValueError(f"Unknown adapter: {name}") from exc


def _stringify(value: Any) -> str:
    if isinstance(value, str):
        return value
    import json

    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
