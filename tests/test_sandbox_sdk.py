import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent_forensics.sandbox import run_sandboxed
from agent_forensics.sdk import instrument_agent, instrument_tool


class SandboxSdkTests(unittest.TestCase):
    def test_local_sandbox(self):
        with tempfile.TemporaryDirectory() as temp:
            result = run_sandboxed(["python3", "-c", "print('ok')"], cwd=temp, env=os.environ.copy(), timeout=10)
            self.assertEqual(result.returncode, 0); self.assertEqual(result.stdout.strip(), "ok")

    @patch("agent_forensics.sandbox.shutil.which", return_value="/usr/bin/docker")
    @patch("agent_forensics.sandbox.subprocess.run")
    def test_docker_sandbox_hardening_args(self, run, which):
        run.return_value.returncode = 0; run.return_value.stdout = ""; run.return_value.stderr = ""
        with tempfile.TemporaryDirectory() as temp:
            run_sandboxed(["python3", "app.py"], cwd=temp, env={"AF_TEST":"1"}, timeout=10, sandbox="docker")
            command = run.call_args[0][0]
            self.assertIn("--network", command); self.assertIn("no-new-privileges", command); self.assertIn("--pids-limit", command)

    def test_sync_and_async_decorators(self):
        @instrument_tool("add")
        def add(a, b): return a + b
        @instrument_agent("runner")
        async def runner(): return await async_add(2, 3)
        @instrument_tool("async-add")
        async def async_add(a, b): return a + b
        self.assertEqual(add(1, 2), 3)
        self.assertEqual(asyncio.run(runner()), 5)


if __name__ == "__main__": unittest.main()
