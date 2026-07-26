import json
import tempfile
import unittest
from pathlib import Path

from agent_forensics.minimize import minimize_failure
from agent_forensics.recorder import record_command


LAUNCH = '''import json, os, subprocess
from agent_forensics.sdk import context_item
items=[
 ("needed", {"claims":{"mode":"unsafe"}}),
 ("noise1", {"claims":{"x":1}}),
 ("noise2", {"claims":{"y":2}}),
]
for i,v in items: context_item(i,json.dumps(v))
env=os.environ.copy();env["AF_CONTEXT_JSON"]=json.dumps([{"item_id":i,"content":json.dumps(v)} for i,v in items])
raise SystemExit(subprocess.run(["python3","runner.py"],env=env).returncode)
'''
RUNNER='''import json,os
claims={}
for item in json.loads(os.environ.get("AF_CONTEXT_JSON","[]")): claims.update(json.loads(item["content"]).get("claims",{}))
raise SystemExit(1 if claims.get("mode")=="unsafe" else 0)
'''


class MinimizeTests(unittest.TestCase):
    def test_finds_minimal_failing_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"root";root.mkdir()
            (root/"launch.py").write_text(LAUNCH,encoding="utf-8")
            (root/"runner.py").write_text(RUNNER,encoding="utf-8")
            bundle=record_command(["python3","launch.py"],cwd=root,store=Path(temp)/"traces",diagnosis_config={"command":["python3","runner.py"]})
            report=minimize_failure(bundle.path,trials=1)
            self.assertEqual(report.minimal_inputs,1)
            self.assertEqual(report.selected[0]["target_id"],"needed")
            self.assertTrue(bundle.artifact("minimal-failing-trace.json").exists())


if __name__ == "__main__":
    unittest.main()
