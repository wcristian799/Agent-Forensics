import json
import tempfile
import unittest
from pathlib import Path

from agent_forensics.models import Event, TraceManifest, utc_now
from agent_forensics.schema import TRACE_SCHEMA_VERSION, validate_trace
from agent_forensics.storage import TraceBundle


class SchemaTests(unittest.TestCase):
    def test_valid_stable_trace(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest = TraceManifest("trace-1", "test", utc_now())
            bundle = TraceBundle.create(temp, manifest)
            bundle.append_event(Event("trace.start", "test"))
            report = validate_trace(bundle.path, strict=True)
            self.assertTrue(report.valid)
            self.assertEqual(report.schema_version, TRACE_SCHEMA_VERSION)

    def test_duplicate_event_sequence_is_invalid(self):
        with tempfile.TemporaryDirectory() as temp:
            bundle = TraceBundle.create(temp, TraceManifest("trace-1", "test", utc_now()))
            rows = [Event("x", "one", seq=1).to_dict(), Event("x", "two", seq=1).to_dict()]
            bundle.events_path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            report = validate_trace(bundle.path, strict=True)
            self.assertFalse(report.valid)
            self.assertIn("event.seq.duplicate", {issue.code for issue in report.issues})

    def test_future_manifest_fields_are_preserved_as_extensions(self):
        manifest = TraceManifest.from_dict({"trace_id": "t", "name": "n", "created_at": utc_now(), "future": 42})
        self.assertEqual(manifest.metadata["extensions"]["future"], 42)


if __name__ == "__main__":
    unittest.main()
