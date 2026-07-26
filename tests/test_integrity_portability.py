import tempfile
import unittest
from pathlib import Path

from agent_forensics.integrity import verify_integrity
from agent_forensics.portability import pack_trace, unpack_trace
from agent_forensics.recorder import record_command
from agent_forensics.replay import replay_trace


class IntegrityPortabilityTests(unittest.TestCase):
    def test_record_pack_unpack_and_replay(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "workspace"; root.mkdir()
            (root / "run.py").write_text("print('portable')\n", encoding="utf-8")
            bundle = record_command(["python3", "run.py"], cwd=root, store=Path(temp) / "traces")
            self.assertTrue(verify_integrity(bundle.path, allow_untracked=False).valid)
            archive = pack_trace(bundle.path, Path(temp) / "trace.aftrace")
            imported = unpack_trace(archive, Path(temp) / "imported")
            self.assertEqual(imported.load_manifest().trace_id, bundle.load_manifest().trace_id)
            self.assertTrue(verify_integrity(imported.path, allow_untracked=False).valid)
            replay = replay_trace(imported.path)
            self.assertTrue(replay.exit_code_matches)
            self.assertTrue(replay.stdout_matches)

    def test_detects_modified_artifact(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "workspace"; root.mkdir()
            (root / "run.py").write_text("print('x')\n", encoding="utf-8")
            bundle = record_command(["python3", "run.py"], cwd=root, store=Path(temp) / "traces")
            bundle.artifact("stdout.txt").write_text("tampered", encoding="utf-8")
            report = verify_integrity(bundle.path)
            self.assertFalse(report.valid)
            self.assertIn("stdout.txt", report.modified)


if __name__ == "__main__":
    unittest.main()
