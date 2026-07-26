import tempfile
import unittest
from pathlib import Path

from agent_forensics.models import Event, TraceManifest, utc_now
from agent_forensics.storage import TraceBundle


class StorageTests(unittest.TestCase):
    def test_round_trip_manifest_and_events(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest = TraceManifest(trace_id="trace-1", name="test", created_at=utc_now())
            bundle = TraceBundle.create(temp, manifest)
            bundle.append_event(Event("test.event", "one", {"x": 1}))
            loaded = bundle.load_manifest()
            events = bundle.load_events()
            self.assertEqual(loaded.trace_id, "trace-1")
            self.assertEqual(events[0].seq, 1)
            self.assertEqual(events[0].payload["x"], 1)

    def test_artifact_path(self):
        bundle = TraceBundle(Path("/tmp/example"))
        self.assertEqual(bundle.artifact("x.txt").name, "x.txt")


if __name__ == "__main__":
    unittest.main()
