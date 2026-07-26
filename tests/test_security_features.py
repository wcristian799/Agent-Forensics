import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from agent_forensics.security import append_audit_event, decrypt_file, encrypt_file, purge_traces, sign_file, verify_audit_log, verify_signature


class SecurityFeatureTests(unittest.TestCase):
    def test_encrypt_decrypt_and_sign(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); source = root / "trace.aftrace"; source.write_bytes(b"secret trace")
            encrypted = encrypt_file(source, root / "trace.aftrace.enc", "correct horse battery staple", iterations=10_000)
            output = decrypt_file(encrypted, root / "restored.aftrace", "correct horse battery staple")
            self.assertEqual(output.read_bytes(), source.read_bytes())
            signature = sign_file(source, "signing-secret")
            self.assertTrue(verify_signature(source, signature, "signing-secret"))
            source.write_bytes(b"tampered")
            self.assertFalse(verify_signature(source, signature, "signing-secret"))

    def test_hash_chained_audit_detects_tampering(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "audit.jsonl"
            append_audit_event(path, "replay", {"trace_id": "a"})
            append_audit_event(path, "diagnose", {"trace_id": "a"})
            self.assertTrue(verify_audit_log(path)["valid"])
            rows = path.read_text().splitlines(); value = json.loads(rows[0]); value["action"] = "changed"; rows[0] = json.dumps(value)
            path.write_text("\n".join(rows) + "\n")
            self.assertFalse(verify_audit_log(path)["valid"])

    def test_retention_purge(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); trace = root / "af_old"; trace.mkdir(); (trace / "manifest.json").write_text("{}")
            old = time.time() - 10 * 86400; os.utime(trace, (old, old))
            dry = purge_traces(root, older_than_days=5, dry_run=True)
            self.assertEqual(dry["traces"], 1); self.assertTrue(trace.exists())
            purge_traces(root, older_than_days=5)
            self.assertFalse(trace.exists())


if __name__ == "__main__": unittest.main()
