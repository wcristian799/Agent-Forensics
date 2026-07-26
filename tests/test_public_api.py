import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import agent_forensics
from agent_forensics.cli import main


class PublicApiTests(unittest.TestCase):
    def test_stable_version_and_exports(self):
        self.assertEqual(agent_forensics.__version__, "1.1.0")
        for name in ("record_command", "replay_trace", "diagnose_trace", "minimize_failure", "run_demo", "integration_status"):
            self.assertTrue(callable(getattr(agent_forensics, name)))

    def test_doctor_and_sdk_cli_execute(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["doctor", "--store", str(Path(temp) / "traces"), "--json"]), 0)
            self.assertIn('"healthy": true', output.getvalue().lower())
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["sdk", "adapters"]), 0)
            self.assertIn("langgraph", output.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["integrations", "status", "--json"]), 0)
            self.assertIn('"GitHub"', output.getvalue())


if __name__ == "__main__":
    unittest.main()
