import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from nsc_engine.models import JobRequest
from nsc_engine import operations
from nsc_engine.events import EventEmitter


def _make_request(
    operation="inspect",
    inputs=None,
    destination_format=None,
    key_path=None,
):
    if inputs is None:
        inputs = ["/tmp/a.nsp"]
    data = {"id": "test-1", "operation": operation, "inputs": inputs}
    if destination_format:
        data["destinationFormat"] = destination_format
    if key_path:
        data["keyPath"] = key_path
    return JobRequest.from_json(json.dumps(data))


class OperationsRoutingTests(unittest.TestCase):
    """Verify each handler calls upstream with the expected arguments."""

    def setUp(self):
        self.key_file = tempfile.NamedTemporaryFile(suffix=".keys", delete=False)
        self.key_file.write(b"header_key = AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA\n")
        self.key_file.close()
        self.key_path = Path(self.key_file.name)
        self.stream = io.StringIO()
        self.emit = EventEmitter(self.stream)

        # Patch _run_upstream across all tests.
        patcher = mock.patch("nsc_engine.operations._run_upstream")
        self.mock_run = patcher.start()
        self.addCleanup(patcher.stop)

        # Default return value.
        proc = mock.MagicMock()
        proc.returncode = 0
        proc.stdout = ""
        proc.stderr = ""
        self.mock_run.return_value = proc

    def tearDown(self):
        os.unlink(self.key_file.name)

    def _first_arg(self):
        """Return the `args` list passed to the first _run_upstream call."""
        return list(self.mock_run.call_args[0][0])

    def test_inspect_routes_to_advfilelist(self):
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "game.nsp"
            inp.write_text("fake nsp", encoding="utf-8")
            req = _make_request("inspect", [str(inp)], key_path=str(self.key_path))

            operations.handle_inspect(req, self.emit)

            args = self._first_arg()
            self.assertIn("--ADVfilelist", args)
            self.assertIn(str(inp), args)

    def test_verify_routes_to_verify_full(self):
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "game.nsp"
            inp.write_text("fake nsp", encoding="utf-8")
            req = _make_request("verify", [str(inp)], key_path=str(self.key_path))

            operations.handle_verify(req, self.emit)

            args = self._first_arg()
            self.assertIn("--verify", args)
            self.assertIn("-vt", args)
            self.assertIn("full", args)

    def test_convert_routes_to_direct_creation(self):
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "game.nsp"
            inp.write_text("fake nsp", encoding="utf-8")
            req = _make_request(
                "convert", [str(inp)], destination_format="xci", key_path=str(self.key_path)
            )

            def fake_find_output(work):
                out = req.key_path.parent / "output.xci"
                out.write_text("fake output", encoding="utf-8")
                return out

            with mock.patch("nsc_engine.operations._find_output", fake_find_output):
                operations.handle_convert(req, self.emit)

            args = self._first_arg()
            self.assertIn("-dc", args)
            self.assertIn("-t", args)
            self.assertIn("xci", args)
            self.assertIn("-o", args)

    def test_pack_routes_to_direct_multi_with_tfile(self):
        with tempfile.TemporaryDirectory() as td:
            inp_a = Path(td) / "a.nsp"
            inp_b = Path(td) / "b.nsp"
            inp_a.write_text("a", encoding="utf-8")
            inp_b.write_text("b", encoding="utf-8")
            req = _make_request(
                "pack", [str(inp_a), str(inp_b)], destination_format="nsp", key_path=str(self.key_path)
            )

            def fake_find_output(work):
                out = req.key_path.parent / "packed.nsp"
                out.write_text("fake output", encoding="utf-8")
                return out

            with mock.patch("nsc_engine.operations._find_output", fake_find_output):
                operations.handle_pack(req, self.emit)

            args = self._first_arg()
            self.assertIn("-dmul", args)
            self.assertIn("-tfile", args)

    def test_pack_preserves_upstream_game_filename(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            inp_a = root / "Mario Kart 8 Deluxe [0100152000022000] [v0].nsp"
            inp_b = root / "[UPD][v3.0.5][0100152000022800][v1376256].nsp"
            inp_a.write_text("base", encoding="utf-8")
            inp_b.write_text("update", encoding="utf-8")
            req = _make_request(
                "pack", [str(inp_a), str(inp_b)],
                destination_format="xci", key_path=str(self.key_path),
            )
            generated_name = (
                "Mario Kart 8 Deluxe [0100152000022000] "
                "[v1376256] (1G+1U).xci"
            )

            def fake_find_output(work):
                out = work / generated_name
                out.write_text("fake output", encoding="utf-8")
                return out

            with mock.patch("nsc_engine.operations._find_output", fake_find_output):
                result = operations.handle_pack(req, self.emit)

            self.assertEqual(result, root / generated_name)
            self.assertTrue((root / generated_name).is_file())
            self.assertFalse((root / "packed.xci").exists())


class OperationsSafetyTests(unittest.TestCase):
    """Verify original files are never mutated."""

    def setUp(self):
        self.key_file = tempfile.NamedTemporaryFile(suffix=".keys", delete=False)
        self.key_file.write(b"header_key = AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA\n")
        self.key_file.close()
        self.key_path = Path(self.key_file.name)
        self.stream = io.StringIO()
        self.emit = EventEmitter(self.stream)

        patcher = mock.patch("nsc_engine.operations._run_upstream")
        self.mock_run = patcher.start()
        self.addCleanup(patcher.stop)
        proc = mock.MagicMock()
        proc.returncode = 0
        proc.stdout = ""
        proc.stderr = ""
        self.mock_run.return_value = proc

    def tearDown(self):
        os.unlink(self.key_file.name)

    def test_inspect_does_not_mutate_input(self):
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "game.nsp"
            inp.write_text("original", encoding="utf-8")
            original_size = inp.stat().st_size
            req = _make_request("inspect", [str(inp)], key_path=str(self.key_path))

            operations.handle_inspect(req, self.emit)

            self.assertEqual(inp.read_text(encoding="utf-8"), "original")
            self.assertEqual(inp.stat().st_size, original_size)

    def test_verify_does_not_mutate_input(self):
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "game.nsp"
            inp.write_text("original", encoding="utf-8")
            req = _make_request("verify", [str(inp)], key_path=str(self.key_path))

            operations.handle_verify(req, self.emit)

            self.assertEqual(inp.read_text(encoding="utf-8"), "original")


if __name__ == "__main__":
    unittest.main()
