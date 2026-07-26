import json
import tempfile
import unittest
from pathlib import Path

from agent_forensics.diagnosis import diagnose_trace
from agent_forensics.recorder import record_command


LAUNCH = '''import json, os, subprocess
from agent_forensics.sdk import context_item
items = [
 {"id":"good", "content":{"claims":{"mode":"safe"}}},
 {"id":"noise", "content":{"claims":{"timeout":5}}},
 {"id":"bad", "content":{"claims":{"mode":"unsafe"}}, "replacement":{"claims":{"mode":"safe"}}}
]
for item in items:
 context_item(item["id"], json.dumps(item["content"], sort_keys=True), replacement=json.dumps(item["replacement"], sort_keys=True) if "replacement" in item else None)
env=os.environ.copy(); env["AF_CONTEXT_JSON"]=json.dumps([{"item_id":i["id"],"content":json.dumps(i["content"], sort_keys=True)} for i in items])
raise SystemExit(subprocess.run(["python3","runner.py"], env=env).returncode)
'''
RUNNER = '''import json, os
items=json.loads(os.environ["AF_CONTEXT_JSON"]); claims={}
for item in items: claims.update(json.loads(item["content"]).get("claims",{}))
raise SystemExit(0 if claims.get("mode")=="safe" else 1)
'''


class DiagnosisTests(unittest.TestCase):
    def test_finds_causal_context_item(self):
        with tempfile.TemporaryDirectory() as temp:
            workspace = Path(temp) / "workspace"
            workspace.mkdir()
            (workspace / "launch.py").write_text(LAUNCH, encoding="utf-8")
            (workspace / "runner.py").write_text(RUNNER, encoding="utf-8")
            bundle = record_command(
                ["python3", "launch.py"],
                cwd=workspace,
                store=Path(temp) / "traces",
                diagnosis_config={"command": ["python3", "runner.py"]},
            )
            report = diagnose_trace(bundle.path, trials=2)
            self.assertEqual(report.baseline_success_rate, 0.0)
            self.assertEqual(report.top_cause, "bad")
            self.assertEqual(report.interventions[0].success_rate, 1.0)
            self.assertTrue(bundle.artifact("diagnosis.json").exists())

    def test_requires_context_events(self):
        with tempfile.TemporaryDirectory() as temp:
            workspace = Path(temp) / "workspace"
            workspace.mkdir()
            (workspace / "run.py").write_text("raise SystemExit(1)", encoding="utf-8")
            bundle = record_command(["python3", "run.py"], cwd=workspace, store=Path(temp) / "traces")
            with self.assertRaises(ValueError):
                diagnose_trace(bundle.path, trials=1)

    def test_reuses_matching_diagnosis_cache(self):
        with tempfile.TemporaryDirectory() as temp:
            workspace = Path(temp) / "workspace"
            workspace.mkdir()
            (workspace / "launch.py").write_text(LAUNCH, encoding="utf-8")
            (workspace / "runner.py").write_text(RUNNER, encoding="utf-8")
            bundle = record_command(
                ["python3", "launch.py"],
                cwd=workspace,
                store=Path(temp) / "traces",
                diagnosis_config={"command": ["python3", "runner.py"]},
            )
            first = diagnose_trace(bundle.path, trials=1, use_cache=True)
            second = diagnose_trace(bundle.path, trials=1, use_cache=True)
            self.assertFalse(first.cached)
            self.assertTrue(second.cached)
            self.assertEqual(first.cache_key, second.cache_key)
            self.assertEqual(first.top_cause, second.top_cause)


if __name__ == "__main__":
    unittest.main()
