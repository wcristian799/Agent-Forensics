import io
import tarfile
import tempfile
import unittest
from pathlib import Path

from agent_forensics.workspace import archive_workspace, diff_snapshots, safe_extract, snapshot_tree


class WorkspaceTests(unittest.TestCase):
    def test_snapshot_and_diff(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "a.txt").write_text("one", encoding="utf-8")
            before = snapshot_tree(root)
            (root / "a.txt").write_text("two", encoding="utf-8")
            (root / "b.txt").write_text("new", encoding="utf-8")
            after = snapshot_tree(root)
            diff = diff_snapshots(before, after)
            self.assertEqual(diff["modified"], ["a.txt"])
            self.assertEqual(diff["added"], ["b.txt"])

    def test_archive_and_extract(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "root"
            out = Path(temp) / "out"
            root.mkdir()
            (root / "a.txt").write_text("content", encoding="utf-8")
            archive = Path(temp) / "x.tar.gz"
            archive_workspace(root, archive)
            safe_extract(archive, out)
            self.assertEqual((out / "a.txt").read_text(encoding="utf-8"), "content")

    def test_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "bad.tar.gz"
            with tarfile.open(archive, "w:gz") as tar:
                info = tarfile.TarInfo("../escape.txt")
                data = b"bad"
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
            with self.assertRaises(ValueError):
                safe_extract(archive, Path(temp) / "out")

    def test_rejects_symbolic_links(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "link.tar.gz"
            with tarfile.open(archive, "w:gz") as tar:
                info = tarfile.TarInfo("link")
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc/passwd"
                tar.addfile(info)
            with self.assertRaises(ValueError):
                safe_extract(archive, Path(temp) / "out")

    def test_snapshot_does_not_follow_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "root"; root.mkdir()
            outside = Path(temp) / "secret.txt"; outside.write_text("secret", encoding="utf-8")
            link = root / "link.txt"
            try:
                link.symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks are unavailable")
            snapshot = snapshot_tree(root)
            self.assertEqual(snapshot["link.txt"], {"skipped": "symlink"})

    def test_extract_enforces_expansion_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "root"; root.mkdir()
            (root / "a.txt").write_text("content", encoding="utf-8")
            archive = Path(temp) / "x.tar.gz"
            archive_workspace(root, archive)
            with self.assertRaises(ValueError):
                safe_extract(archive, Path(temp) / "out", max_total_bytes=1)


if __name__ == "__main__":
    unittest.main()
