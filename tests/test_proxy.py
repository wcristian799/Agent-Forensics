import json
import tempfile
import threading
import unittest
import http.client
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from agent_forensics.cassette import Cassette
from agent_forensics.proxy import MAX_REQUEST_BODY, _handler_factory, build_upstream_url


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


    def test_head_record_and_replay(self):
        class Upstream(BaseHTTPRequestHandler):
            def do_HEAD(self):  # noqa: N802
                self.send_response(204)
                self.send_header("x-upstream", "head-ok")
                self.end_headers()

            def log_message(self, *_):
                return

        with tempfile.TemporaryDirectory() as temp:
            upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
            threading.Thread(target=upstream.serve_forever, daemon=True).start()
            cassette = Cassette(Path(temp) / "head-cassette.jsonl")
            recorder = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                _handler_factory(f"http://127.0.0.1:{upstream.server_port}", Path(temp) / "record", "record", cassette),
            )
            threading.Thread(target=recorder.serve_forever, daemon=True).start()
            try:
                request = urllib.request.Request(f"http://127.0.0.1:{recorder.server_port}/health", method="HEAD")
                with urllib.request.urlopen(request, timeout=5) as response:
                    self.assertEqual(response.status, 204)
                    self.assertEqual(response.headers["x-agent-forensics-replay"], "0")
                    self.assertEqual(response.read(), b"")
            finally:
                recorder.shutdown()
                recorder.server_close()
                upstream.shutdown()
                upstream.server_close()

            replayer = ThreadingHTTPServer(("127.0.0.1", 0), _handler_factory(None, Path(temp) / "replay", "replay", cassette))
            threading.Thread(target=replayer.serve_forever, daemon=True).start()
            try:
                request = urllib.request.Request(f"http://127.0.0.1:{replayer.server_port}/health", method="HEAD")
                with urllib.request.urlopen(request, timeout=5) as response:
                    self.assertEqual(response.status, 204)
                    self.assertEqual(response.headers["x-agent-forensics-replay"], "1")
                    self.assertEqual(response.read(), b"")
            finally:
                replayer.shutdown()
                replayer.server_close()

    def test_rejects_oversized_request_without_reading_body(self):
        with tempfile.TemporaryDirectory() as temp:
            server = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                _handler_factory(None, Path(temp) / "traces", "replay", Cassette(Path(temp) / "cassette.jsonl")),
            )
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                connection.putrequest("POST", "/v1/test")
                connection.putheader("Content-Length", str(MAX_REQUEST_BODY + 1))
                connection.endheaders()
                response = connection.getresponse()
                self.assertEqual(response.status, 413)
                response.read()
                connection.close()
            finally:
                server.shutdown()
                server.server_close()



if __name__ == "__main__":
    unittest.main()
