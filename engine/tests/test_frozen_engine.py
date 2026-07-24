import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


def _frozen_engine():
    """Return the path to the frozen engine binary, or skip the test."""
    path = os.environ.get("NSCB_FROZEN_ENGINE")
    if path:
        candidate = Path(path)
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
    repo_root = Path(__file__).resolve().parents[2]
    candidate = repo_root / "dist" / "engine" / "nsc-engine" / "nsc-engine"
    if candidate.is_file() and os.access(candidate, os.X_OK):
        return candidate
    raise unittest.SkipTest("frozen engine not found — set NSCB_FROZEN_ENGINE or build first")


class FrozenEngineTests(unittest.TestCase):
    def test_frozen_engine_finds_bundled_runtime_python(self):
        engine = _frozen_engine()
        runtime_python = engine.parent / "venv" / "bin" / "python3"
        if not runtime_python.is_file():
            self.skipTest("staged runtime venv not found")

        result = subprocess.run(
            [str(runtime_python), "--version"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_invalid_key_returns_error_events_with_no_key_contents(self):
        engine = _frozen_engine()

        with tempfile.NamedTemporaryFile(suffix=".keys", delete=False) as kf:
            kf.write(b"header_key = ZZZ\n")
            key_path = kf.name

        try:
            request = json.dumps(
                {"id": "keys", "operation": "validateKeys", "keyPath": key_path}
            )
            result = subprocess.run(
                [str(engine)],
                input=request + "\n",
                capture_output=True,
                text=True,
                timeout=10,
                cwd=os.path.dirname(key_path),
            )
            events = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
            kinds = [e["kind"] for e in events]

            self.assertIn("started", kinds)
            self.assertIn("error", kinds)
            # Verify no key values leaked
            self.assertNotIn("ZZZ", result.stdout)
            self.assertNotIn("ZZZ", result.stderr)
        finally:
            os.unlink(key_path)


if __name__ == "__main__":
    unittest.main()
