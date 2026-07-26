import json
import tempfile
import unittest
from pathlib import Path

from agent_forensics.diagnosis import diagnose_trace
from agent_forensics.recorder import record_command


LAUNCH = '''import json, os, subprocess
from agent_forensics.sdk import message, tool_call
message("system", {"claims":{"mode":"safe"}}, message_id="msg-good")
tool_call("cache", {}, {"claims":{"mode":"unsafe"}}, call_id="tool-bad", replacement={"claims":{"mode":"safe"}})
active=[
 {"event_type":"agent.message","target_id":"msg-good","value":{"claims":{"mode":"safe"}}},
 {"event_type":"tool.call","target_id":"tool-bad","value":{"claims":{"mode":"unsafe"}}},
]
env=os.environ.copy(); env["AF_INTERVENTION_JSON"]=json.dumps(active)
raise SystemExit(subprocess.run(["python3","runner.py"], env=env).returncode)
'''
RUNNER = '''import json, os
claims={}
for item in json.loads(os.environ.get("AF_INTERVENTION_JSON","[]")):
 value=item.get("value")
 if isinstance(value,dict): claims.update(value.get("claims",{}))
raise SystemExit(0 if claims.get("mode")=="safe" else 1)
'''


class InterventionTests(unittest.TestCase):
    def test_tool_output_intervention(self):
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
            report = diagnose_trace(bundle.path, trials=1)
            self.assertEqual(report.top_cause, "tool-bad")
            self.assertEqual(report.top_cause_type, "tool.call")
            self.assertEqual(report.interventions[0].success_rate, 1.0)


if __name__ == "__main__":
    unittest.main()
