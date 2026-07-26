import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent_forensics.adapters import AG2Adapter, CrewAIAdapter, LangGraphAdapter, MCPClientAdapter, OpenAIAgentsAdapter, get_adapter


class AdapterTests(unittest.TestCase):
    def test_all_adapters_emit_framework_events(self):
        with tempfile.TemporaryDirectory() as temp:
            event_file = Path(temp) / "events.jsonl"
            with patch.dict(os.environ, {"AF_EVENT_FILE": str(event_file)}):
                LangGraphAdapter().on_message("user", "hello", message_id="m1")
                AG2Adapter().record_agent_message("a", "b", "hi", message_id="m2")
                CrewAIAdapter().on_task_start("task")
                OpenAIAgentsAdapter().on_agent_start("agent", "input")
                MCPClientAdapter().record_call_tool("read", {"x": 1}, {"ok": True}, call_id="t1")
            rows = [json.loads(line) for line in event_file.read_text(encoding="utf-8").splitlines()]
            self.assertGreaterEqual(len(rows), 5)
            self.assertIn("agent.message", {row["type"] for row in rows})
            self.assertIn("tool.call", {row["type"] for row in rows})

    def test_factory(self):
        self.assertIsInstance(get_adapter("autogen"), AG2Adapter)
        with self.assertRaises(ValueError):
            get_adapter("missing")


if __name__ == "__main__":
    unittest.main()
