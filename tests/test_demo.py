import tempfile
import unittest
from pathlib import Path

from agent_forensics.demo import run_demo


class DemoTests(unittest.TestCase):
    def test_end_to_end_demo_finds_stale_context_and_preserves_unrelated_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "demo"
            root.mkdir()
            marker = root / "keep-me.txt"
            marker.write_text("safe", encoding="utf-8")
            report = run_demo(output=root, trials=1, workers=1)
            self.assertNotEqual(report.original_exit_code, 0)
            self.assertTrue(report.replay_exit_match)
            self.assertTrue(report.replay_stdout_match)
            self.assertEqual(report.top_cause, "ctx-stale-api-cache")
            self.assertEqual(report.top_cause_type, "context.item")
            self.assertEqual(report.baseline_success_rate, 0.0)
            self.assertEqual(report.best_success_rate, 1.0)
            self.assertGreater(report.reduction_ratio, 0.0)
            self.assertTrue((root / "demo-report.json").is_file())
            self.assertEqual(marker.read_text(encoding="utf-8"), "safe")


if __name__ == "__main__":
    unittest.main()
