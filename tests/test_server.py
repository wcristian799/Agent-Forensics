import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from agent_forensics.recorder import record_command
from agent_forensics.server import ServerConfig, handler_factory, list_traces, parse_listen, render_dashboard, serve_api


class ServerTests(unittest.TestCase):
    def test_inventory_dashboard_and_authenticated_api(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "workspace"; root.mkdir()
            (root / "run.py").write_text("print('server')\n", encoding="utf-8")
            store = Path(temp) / "traces"
            bundle = record_command(["python3", "run.py"], cwd=root, store=store)
            self.assertEqual(list_traces(store)[0]["trace_id"], bundle.load_manifest().trace_id)
            self.assertIn("Agent Forensics 1.1", render_dashboard(store))

            config = ServerConfig(store=store, token="secret", allow_execution=False, audit_log=store / "audit.jsonl")
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler_factory(config))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{server.server_port}"
            try:
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(base + "/api/v1/health", timeout=5)
                self.assertEqual(caught.exception.code, 401)
                request = urllib.request.Request(base + "/api/v1/traces", headers={"Authorization": "Bearer secret"})
                with urllib.request.urlopen(request, timeout=5) as response:
                    value = json.loads(response.read())
                self.assertEqual(value["traces"][0]["trace_id"], bundle.load_manifest().trace_id)

                request = urllib.request.Request(base + "/api/v1/integrations", headers={"Authorization": "Bearer secret"})
                with urllib.request.urlopen(request, timeout=5) as response:
                    integrations = json.loads(response.read())["integrations"]
                self.assertTrue(any(item["name"] == "GitHub" for item in integrations))

                body = b"{}"
                request = urllib.request.Request(
                    base + f"/api/v1/traces/{bundle.load_manifest().trace_id}/replay",
                    data=body,
                    method="POST",
                    headers={"Authorization": "Bearer secret", "Content-Type": "application/json"},
                )
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(request, timeout=5)
                self.assertEqual(caught.exception.code, 403)
            finally:
                server.shutdown(); server.server_close()

    def test_parse_ipv4_and_ipv6_listen(self):
        self.assertEqual(parse_listen("127.0.0.1:8000"), ("127.0.0.1", 8000))
        self.assertEqual(parse_listen("[::1]:8000"), ("::1", 8000))

    def test_remote_bind_requires_token(self):
        with self.assertRaises(ValueError):
            serve_api("0.0.0.0:0", store="/tmp/agent-forensics-test", token=None)


if __name__ == "__main__":
    unittest.main()

class ServerDocumentTests(unittest.TestCase):
    def test_metrics_and_openapi_document(self):
        from agent_forensics.server import openapi_document, store_metrics
        with tempfile.TemporaryDirectory() as temp:
            metrics = store_metrics(temp)
            self.assertEqual(metrics["traces"], 0)
        document = openapi_document()
        self.assertEqual(document["openapi"], "3.1.0")
        self.assertIn("/api/v1/metrics", document["paths"])
