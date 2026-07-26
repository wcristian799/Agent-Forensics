import tempfile
import unittest
from pathlib import Path

from agent_forensics.cassette import Cassette, request_key


class CassetteTests(unittest.TestCase):
    def test_record_and_lookup_exact_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            cassette = Cassette(Path(temp) / "network.jsonl")
            cassette.append(method="POST", path="/v1/chat", request_body=b'{"x":1}', status=200, response_headers={"content-type": "application/json"}, response_body=b'{"ok":true}')
            hit = cassette.lookup("POST", "/v1/chat", b'{"x":1}')
            self.assertIsNotNone(hit)
            self.assertEqual(hit.response_body, b'{"ok":true}')
            self.assertIsNone(cassette.lookup("POST", "/v1/chat", b'{"x":2}'))
            self.assertEqual(cassette.count(), 1)

    def test_request_key_is_stable(self):
        self.assertEqual(request_key("GET", "/x", b""), request_key("GET", "/x", b""))


if __name__ == "__main__":
    unittest.main()
