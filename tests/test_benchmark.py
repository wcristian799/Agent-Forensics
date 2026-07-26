import tempfile
import unittest
from pathlib import Path

from agent_forensics.benchmark import run_benchmark


class BenchmarkTests(unittest.TestCase):
    def test_first_three_cases_localize_top1(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            report = run_benchmark(root / "benchmarks" / "cases.json", output_dir=temp, trials=1, limit=3)
            self.assertEqual(report.cases, 3)
            self.assertEqual(report.causal_top1_accuracy, 1.0)
            self.assertEqual(report.input_type_counts, {"context.item": 1, "agent.message": 1, "tool.call": 1})
            self.assertTrue((Path(temp) / "report.md").exists())


if __name__ == "__main__":
    unittest.main()
