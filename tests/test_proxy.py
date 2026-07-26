import json
import tempfile
import threading
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from agent_forensics.cassette import Cassette
from agent_forensics.proxy import _handler_factory, build_upstream_url


class ProxyTests(unittest.TestCase):
    def test_build_upstream_url(self):
        self.assertEqual(build_upstream_url("https://api.example.com/v1", "/responses?x=1"), "https://api.example.com/v1/responses?x=1")

    def test_record_then_replay_without_upstream(self):
        class Upstream(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("content-length", "0"))
                value = json.loads(self.rfile.read(length))
                body = json.dumps({"echo": value, "source": "upstream"}).encode("utf-8")
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                return

        with tempfile.TemporaryDirectory() as temp:
            upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
            threading.Thread(target=upstream.serve_forever, daemon=True).start()
            cassette = Cassette(Path(temp) / "cassette.jsonl")
            recorder = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                _handler_factory(
                    f"http://127.0.0.1:{upstream.server_port}",
                    Path(temp) / "record-traces",
                    "record",
                    cassette,
                ),
            )
            threading.Thread(target=recorder.serve_forever, daemon=True).start()
            try:
                request = urllib.request.Request(
                    f"http://127.0.0.1:{recorder.server_port}/v1/test",
                    data=b'{"x":1}',
                    headers={"content-type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=5) as response:
                    expected = response.read()
                    self.assertEqual(response.headers["x-agent-forensics-replay"], "0")
            finally:
                recorder.shutdown()
                recorder.server_close()
                upstream.shutdown()
                upstream.server_close()

            replayer = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                _handler_factory(None, Path(temp) / "replay-traces", "replay", cassette),
            )
            threading.Thread(target=replayer.serve_forever, daemon=True).start()
            try:
                request = urllib.request.Request(
                    f"http://127.0.0.1:{replayer.server_port}/v1/test",
                    data=b'{"x":1}',
                    headers={"content-type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=5) as response:
                    self.assertEqual(response.headers["x-agent-forensics-replay"], "1")
                    self.assertEqual(response.read(), expected)
            finally:
                replayer.shutdown()
                replayer.server_close()


if __name__ == "__main__":
    unittest.main()
