import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nsc_engine.models import JobRequest, RequestError
from nsc_engine.events import EventEmitter
from nsc_engine.protocol import main


class JobRequestTests(unittest.TestCase):
    def test_parses_supported_file_operation(self):
        request = JobRequest.from_json(
            '{"id":"1","operation":"inspect","inputs":["/tmp/a.nsp"]}'
        )

        self.assertEqual(request.operation, "inspect")
        self.assertEqual(request.inputs, (Path("/tmp/a.nsp"),))

    def test_rejects_unsupported_operation(self):
        with self.assertRaises(RequestError):
            JobRequest.from_json('{"id":"1","operation":"erase","inputs":[]}')

    def test_rejects_non_string_operations_as_request_errors(self):
        for operation in ([], {}, None):
            with self.subTest(operation=operation), self.assertRaises(RequestError):
                JobRequest.from_json(
                    json.dumps({"id": "1", "operation": operation, "inputs": []})
                )

    def test_rejects_empty_id(self):
        with self.assertRaises(RequestError):
            JobRequest.from_json(
                '{"id":"","operation":"inspect","inputs":["/tmp/a.nsp"]}'
            )

    def test_rejects_empty_file_operation_inputs(self):
        with self.assertRaises(RequestError):
            JobRequest.from_json('{"id":"1","operation":"verify","inputs":[]}')

    def test_rejects_non_absolute_input(self):
        with self.assertRaises(RequestError):
            JobRequest.from_json(
                '{"id":"1","operation":"rename","inputs":["a.nsp"]}'
            )

    def test_rejects_unsupported_input_extension(self):
        with self.assertRaises(RequestError):
            JobRequest.from_json(
                '{"id":"1","operation":"inspect","inputs":["/tmp/a.zip"]}'
            )

    def test_rejects_macos_appledouble_metadata_files(self):
        with self.assertRaises(RequestError):
            JobRequest.from_json(
                '{"id":"1","operation":"inspect","inputs":["/tmp/._game.nsp"]}'
            )

    def test_accepts_all_supported_extensions_case_insensitively(self):
        request = JobRequest.from_json(
            '{"id":"1","operation":"pack","inputs":['
            '"/tmp/a.nsp","/tmp/b.xci","/tmp/c.nsz","/tmp/d.xcz","/tmp/e.NSX"],'
            '"destinationFormat":"xci"}'
        )

        self.assertEqual(len(request.inputs), 5)
        self.assertEqual(request.destination_format, "xci")

    def test_rejects_invalid_destination_format(self):
        with self.assertRaises(RequestError):
            JobRequest.from_json(
                '{"id":"1","operation":"convert","inputs":["/tmp/a.nsp"],'
                '"destinationFormat":"zip"}'
            )

    def test_validate_keys_accepts_absolute_key_path_without_inputs(self):
        request = JobRequest.from_json(
            '{"id":"keys","operation":"validateKeys","keyPath":"/tmp/prod.keys"}'
        )

        self.assertEqual(request.inputs, ())
        self.assertEqual(request.key_path, Path("/tmp/prod.keys"))

    def test_rejects_non_absolute_key_path(self):
        with self.assertRaises(RequestError):
            JobRequest.from_json(
                '{"id":"keys","operation":"validateKeys","keyPath":"prod.keys"}'
            )

    def test_rejects_embedded_nul_in_every_path_field(self):
        requests = (
            {
                "id": "1",
                "operation": "inspect",
                "inputs": ["/tmp/a\0.nsp"],
            },
            {
                "id": "keys",
                "operation": "validateKeys",
                "keyPath": "/tmp/a\0.keys",
            },
            {
                "id": "1",
                "operation": "inspect",
                "inputs": ["/tmp/a.nsp"],
                "outputDirectory": "/tmp/out\0put",
            },
        )

        for request in requests:
            with self.subTest(request=request), self.assertRaises(RequestError):
                JobRequest.from_json(json.dumps(request))


class EventEmitterTests(unittest.TestCase):
    def test_emits_one_compact_json_object_and_newline(self):
        stream = io.StringIO()
        emitter = EventEmitter(stream)

        emitter.emit(
            "job-1",
            "progress",
            "working",
            progress=0.5,
            payload={"stage": "read"},
        )

        self.assertEqual(
            stream.getvalue(),
            '{"jobID":"job-1","kind":"progress","message":"working",'
            '"progress":0.5,"payload":{"stage":"read"}}\n',
        )

    def test_omits_optional_fields_when_not_supplied(self):
        stream = io.StringIO()

        EventEmitter(stream).emit("job-1", "started", "started")

        self.assertEqual(
            json.loads(stream.getvalue()),
            {"jobID": "job-1", "kind": "started", "message": "started"},
        )

    def test_rejects_nan_progress_without_writing(self):
        stream = io.StringIO()

        with self.assertRaises(ValueError):
            EventEmitter(stream).emit(
                "job-1", "progress", "working", progress=float("nan")
            )

        self.assertEqual(stream.getvalue(), "")

    def test_rejects_infinite_progress_without_writing(self):
        for progress in (float("inf"), float("-inf")):
            with self.subTest(progress=progress):
                stream = io.StringIO()
                with self.assertRaises(ValueError):
                    EventEmitter(stream).emit(
                        "job-1", "progress", "working", progress=progress
                    )
                self.assertEqual(stream.getvalue(), "")

    def test_rejects_non_finite_numbers_in_payload(self):
        stream = io.StringIO()

        with self.assertRaises(ValueError):
            EventEmitter(stream).emit(
                "job-1", "progress", "working", payload={"value": float("nan")}
            )

        self.assertEqual(stream.getvalue(), "")


class CLITests(unittest.TestCase):
    def test_validate_keys_emits_started_then_completed(self):
        with tempfile.TemporaryDirectory() as directory:
            key_path = Path(directory) / "prod.keys"
            key_path.write_text("header_key = " + "A" * 64, encoding="utf-8")
            request = json.dumps(
                {
                    "id": "keys",
                    "operation": "validateKeys",
                    "keyPath": str(key_path),
                }
            )
            stdout = io.StringIO()

            exit_code = main(io.StringIO(request + "\n"), stdout)

        events = [json.loads(line) for line in stdout.getvalue().splitlines()]
        self.assertEqual(exit_code, 0)
        self.assertEqual([event["kind"] for event in events], ["started", "completed"])
        self.assertTrue(events[-1]["payload"]["syntaxValid"])

    def test_file_operation_without_key_path_is_a_request_error(self):
        stdout = io.StringIO()

        exit_code = main(
            io.StringIO(
                '{"id":"1","operation":"inspect","inputs":["/tmp/a.nsp"]}\n'
            ),
            stdout,
        )

        events = [json.loads(line) for line in stdout.getvalue().splitlines()]
        self.assertEqual(exit_code, 2)
        self.assertEqual([event["kind"] for event in events], ["started", "error"])
        self.assertIn("keyPath", events[-1]["message"])

    def test_rejects_more_than_one_request(self):
        stdout = io.StringIO()

        exit_code = main(
            io.StringIO(
                '{"id":"1","operation":"inspect","inputs":["/tmp/a.nsp"]}\n'
                '{"id":"2","operation":"inspect","inputs":["/tmp/b.nsp"]}\n'
            ),
            stdout,
        )

        self.assertEqual(exit_code, 2)
        self.assertEqual(json.loads(stdout.getvalue())["kind"], "error")

    def test_malformed_operations_are_request_errors(self):
        for operation in ([], {}, None):
            with self.subTest(operation=operation):
                stdout = io.StringIO()
                request = json.dumps(
                    {"id": "1", "operation": operation, "inputs": []}
                )

                exit_code = main(io.StringIO(request + "\n"), stdout)

                self.assertEqual(exit_code, 2)
                self.assertEqual(json.loads(stdout.getvalue())["kind"], "error")

    def test_nul_key_path_is_a_request_error(self):
        stdout = io.StringIO()
        request = json.dumps(
            {"id": "keys", "operation": "validateKeys", "keyPath": "/tmp/a\0.keys"}
        )

        exit_code = main(io.StringIO(request + "\n"), stdout)

        self.assertEqual(exit_code, 2)
        self.assertEqual(json.loads(stdout.getvalue())["kind"], "error")

    def test_keyboard_interrupt_emits_cancelled_error(self):
        stdout = io.StringIO()
        request = JobRequest.from_json(
            '{"id":"1","operation":"inspect","inputs":["/tmp/a.nsp"]}'
        )

        with patch("nsc_engine.protocol.read_request", return_value=request), patch(
            "nsc_engine.protocol.dispatch", side_effect=KeyboardInterrupt
        ):
            exit_code = main(io.StringIO(), stdout)

        event = json.loads(stdout.getvalue().splitlines()[-1])
        self.assertEqual(exit_code, 130)
        self.assertEqual(event["kind"], "error")
        self.assertEqual(event["message"], "cancelled")

    def test_unexpected_exception_is_redacted(self):
        stdout = io.StringIO()
        request = JobRequest.from_json(
            '{"id":"1","operation":"inspect","inputs":["/tmp/a.nsp"]}'
        )

        with patch("nsc_engine.protocol.read_request", return_value=request), patch(
            "nsc_engine.protocol.dispatch",
            side_effect=RuntimeError("secret key AABBCC"),
        ):
            exit_code = main(io.StringIO(), stdout)

        event = json.loads(stdout.getvalue().splitlines()[-1])
        self.assertEqual(exit_code, 1)
        self.assertEqual(event["kind"], "engineFailure")
        self.assertNotIn("secret", stdout.getvalue())
        self.assertNotIn("AABBCC", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
