import tempfile
import unittest
from pathlib import Path

from agent_forensics.recorder import record_command
from agent_forensics.webapp import render_trace_html, trace_payload


class WebAppTests(unittest.TestCase):
    def test_render_trace_explorer(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"root";root.mkdir();(root/"run.py").write_text("print('x')",encoding="utf-8")
            bundle=record_command(["python3","run.py"],cwd=root,store=Path(temp)/"traces")
            payload=trace_payload(bundle.path)
            html=render_trace_html(bundle.path)
            self.assertGreater(len(payload["nodes"]),0)
            self.assertIn("Agent Forensics Trace Explorer",html)
            self.assertIn(bundle.load_manifest().trace_id,html)


if __name__ == "__main__":
    unittest.main()
