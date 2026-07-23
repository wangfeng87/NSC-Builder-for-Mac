import os
import unittest
from pathlib import Path

from nsc_engine.workspace import JobWorkspace, commit_output


class JobWorkspaceTests(unittest.TestCase):
    def test_creates_and_cleans_up_temporary_directory(self):
        with JobWorkspace("test-job") as work:
            self.assertTrue(work.is_dir())
            self.assertIn("test-job", work.name)
            old_path = str(work)
        self.assertFalse(Path(old_path).exists())

    def test_path_is_accessible_during_context(self):
        with JobWorkspace("test-job") as work:
            test_file = work / "test.txt"
            test_file.write_text("hello", encoding="utf-8")
            self.assertEqual(test_file.read_text(encoding="utf-8"), "hello")

    def test_commit_output_replaces_destination_atomically(self):
        with JobWorkspace("test-job") as work:
            source = work / "output.nsp"
            source.write_text("content", encoding="utf-8")
            dest = work / "final.nsp"
            commit_output(source, dest)
            self.assertFalse(source.exists())
            self.assertTrue(dest.is_file())
            self.assertEqual(dest.read_text(encoding="utf-8"), "content")

    def test_commit_output_raises_when_source_missing(self):
        with JobWorkspace("test-job") as work:
            with self.assertRaises(FileNotFoundError):
                commit_output(work / "nonexistent.nsp", work / "target.nsp")


if __name__ == "__main__":
    unittest.main()
