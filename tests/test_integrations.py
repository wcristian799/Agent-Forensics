import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent_forensics.integrations import github_notify, gitlab_notify, slack_notify, write_ci_summary
from agent_forensics.models import TraceManifest, utc_now
from agent_forensics.storage import TraceBundle


class FakeResponse:
    status = 201
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return b'{"ok":true}'


class IntegrationTests(unittest.TestCase):
    def make_trace(self, root: Path) -> Path:
        bundle = TraceBundle.create(root, TraceManifest("af_demo", "demo", utc_now(), status="failed", command=["python", "agent.py"], exit_code=1))
        bundle.artifact("diagnosis.json").write_text(json.dumps({"top_cause":"tool-stale","top_cause_type":"tool.call","top_confidence":0.91,"baseline_success_rate":0.0}), encoding="utf-8")
        return bundle.path

    @patch("agent_forensics.integrations.urlopen", return_value=FakeResponse())
    def test_github_gitlab_slack_requests(self, mocked):
        with tempfile.TemporaryDirectory() as temp:
            trace = self.make_trace(Path(temp))
            github_notify(trace, repo="owner/repo", issue=7, token="token")
            self.assertIn("/repos/owner/repo/issues/7/comments", mocked.call_args[0][0].full_url)
            gitlab_notify(trace, project="group/project", issue=3, token="token")
            self.assertIn("projects/group%2Fproject/issues/3/notes", mocked.call_args[0][0].full_url)
            slack_notify(trace, webhook_url="https://hooks.slack.test/x")
            payload = json.loads(mocked.call_args[0][0].data)
            self.assertIn("blocks", payload)

    def test_ci_summary(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); trace = self.make_trace(root); output = write_ci_summary(trace, root / "summary.md")
            self.assertIn("tool-stale", output.read_text())


if __name__ == "__main__": unittest.main()
