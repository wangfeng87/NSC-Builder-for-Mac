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


if __name__ == "__main__":
    unittest.main()
