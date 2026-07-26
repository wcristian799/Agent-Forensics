import json
import tempfile
import unittest
from pathlib import Path

from agent_forensics.recorder import record_command
from agent_forensics.replay import replay_trace


class RecorderReplayTests(unittest.TestCase):
    def test_records_and_replays_command(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "workspace"
            store = Path(temp) / "traces"
            root.mkdir()
            (root / "run.py").write_text("print('hello-forensics')\n", encoding="utf-8")
            bundle = record_command(["python3", "run.py"], cwd=root, store=store)
            manifest = bundle.load_manifest()
            self.assertEqual(manifest.status, "passed")
            self.assertTrue(bundle.artifact("workspace-before.tar.gz").exists())
            result = replay_trace(bundle.path)
            self.assertTrue(result.exit_code_matches)
            self.assertTrue(result.stdout_matches)

    def test_captures_workspace_change(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "workspace"
            root.mkdir()
            (root / "run.py").write_text("from pathlib import Path\nPath('made.txt').write_text('x')\n", encoding="utf-8")
            bundle = record_command(["python3", "run.py"], cwd=root, store=Path(temp) / "traces")
            changes = json.loads(bundle.artifact("workspace-diff.json").read_text(encoding="utf-8"))
            self.assertIn("made.txt", changes["added"])

    def test_failed_command_status(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "workspace"
            root.mkdir()
            (root / "run.py").write_text("raise SystemExit(7)\n", encoding="utf-8")
            bundle = record_command(["python3", "run.py"], cwd=root, store=Path(temp) / "traces")
            self.assertEqual(bundle.load_manifest().exit_code, 7)
            self.assertEqual(bundle.load_manifest().status, "failed")


if __name__ == "__main__":
    unittest.main()
