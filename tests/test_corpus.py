import json
import tempfile
import unittest
from pathlib import Path

from agent_forensics.corpus import import_swebench, validate_corpus


class CorpusTests(unittest.TestCase):
    def test_imports_swebench_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/"rows.json"
            source.write_text(json.dumps({"rows":[{"row":{"instance_id":"org__repo-1","repo":"org/repo","problem_statement":"fix bug","base_commit":"abc","patch":"diff","test_patch":"","FAIL_TO_PASS":"[\"test_x\"]","PASS_TO_PASS":"[]"}}]}),encoding="utf-8")
            output=Path(temp)/"corpus.jsonl"
            cases=import_swebench(source,output)
            self.assertEqual(cases[0].repository,"org/repo")
            self.assertEqual(cases[0].fail_to_pass,["test_x"])
            self.assertEqual(len(validate_corpus(output)),1)


if __name__ == "__main__":
    unittest.main()
