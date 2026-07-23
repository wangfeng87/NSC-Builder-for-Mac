import tempfile
import unittest
from pathlib import Path

from nsc_engine.output import collision_safe_path


class CollisionSafePathTests(unittest.TestCase):
    def test_inserts_numeric_suffix_before_extension_for_reserved_path(self):
        self.assertEqual(
            collision_safe_path(Path("Game.xci"), {Path("Game.xci")}),
            Path("Game (2).xci"),
        )

    def test_skips_filesystem_and_reserved_collisions(self):
        with tempfile.TemporaryDirectory() as directory:
            desired = Path(directory) / "Game.xci"
            desired.touch()
            second = Path(directory) / "Game (2).xci"

            result = collision_safe_path(desired, {second})

            self.assertEqual(result, Path(directory) / "Game (3).xci")
            self.assertTrue(desired.exists())

    def test_returns_desired_path_when_available(self):
        desired = Path("Game.nsp")

        self.assertEqual(collision_safe_path(desired, set()), desired)

    def test_treats_broken_symlinks_as_occupied(self):
        with tempfile.TemporaryDirectory() as directory:
            desired = Path(directory) / "Game.xci"
            desired.symlink_to(Path(directory) / "missing-first.xci")
            second = Path(directory) / "Game (2).xci"
            second.symlink_to(Path(directory) / "missing-second.xci")

            result = collision_safe_path(desired, set())

            self.assertEqual(result, Path(directory) / "Game (3).xci")
            self.assertTrue(desired.is_symlink())
            self.assertTrue(second.is_symlink())

    def test_reserved_paths_are_compared_case_insensitively(self):
        self.assertEqual(
            collision_safe_path(Path("Game.xci"), {Path("game.XCI")}),
            Path("Game (2).xci"),
        )


if __name__ == "__main__":
    unittest.main()
