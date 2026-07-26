import json
import tempfile
import unittest
from pathlib import Path

from agent_forensics.performance import cache_stats, create_cas_snapshot, prune_cache, restore_cas_snapshot


class PerformanceTests(unittest.TestCase):
    def test_incremental_snapshot_reuses_blobs_and_restores(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source"; source.mkdir()
            (source / "a.txt").write_text("same", encoding="utf-8")
            (source / "b.txt").write_text("same", encoding="utf-8")
            cache = root / "cache"
            first = create_cas_snapshot(source, cache, root / "first.json")
            second = create_cas_snapshot(source, cache, root / "second.json")
            self.assertEqual(first.files, 2)
            self.assertGreaterEqual(second.blobs_reused, 2)
            restored = restore_cas_snapshot(root / "second.json", root / "restored")
            self.assertEqual((restored / "a.txt").read_text(), "same")
            self.assertEqual(cache_stats(cache)["objects"], 1)

    def test_cache_prune(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); source = root / "source"; source.mkdir()
            (source / "large.bin").write_bytes(b"x" * 100)
            create_cas_snapshot(source, root / "cache", root / "index.json")
            report = prune_cache(root / "cache", max_bytes=0)
            self.assertEqual(report["bytes_after"], 0)


if __name__ == "__main__": unittest.main()
