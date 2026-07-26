import subprocess
import tempfile
import unittest
from pathlib import Path

from agent_forensics.checkpoint import create_checkpoint, detect_checkpoint_mode, restore_checkpoint


class CheckpointTests(unittest.TestCase):
    def test_archive_and_oci_round_trip(self):
        for mode in ("archive", "oci"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                root = Path(temp) / "root"; root.mkdir()
                (root / "a.txt").write_text("hello", encoding="utf-8")
                checkpoint = Path(temp) / f"checkpoint-{mode}.tar.gz"
                create_checkpoint(root, checkpoint, mode=mode)
                self.assertEqual(detect_checkpoint_mode(checkpoint), mode)
                output = Path(temp) / "out"
                restore_checkpoint(checkpoint, output, mode=mode)
                self.assertEqual((output / "a.txt").read_text(encoding="utf-8"), "hello")

    def test_git_checkpoint_preserves_workspace(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "repo"; root.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            (root / "a.txt").write_text("base", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True)
            (root / "a.txt").write_text("dirty", encoding="utf-8")
            checkpoint = Path(temp) / "git.afcp.tar.gz"
            info = create_checkpoint(root, checkpoint, mode="git")
            self.assertTrue(info.git_head)
            output = Path(temp) / "out"
            restore_checkpoint(checkpoint, output, mode="git")
            self.assertEqual((output / "a.txt").read_text(encoding="utf-8"), "dirty")


if __name__ == "__main__":
    unittest.main()
