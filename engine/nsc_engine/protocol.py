"""Protocol: request parsing, dispatch, and NDJSON event emission."""

import sys
from pathlib import Path
from typing import Any, Dict, Optional, TextIO

from . import operations
from .events import EventEmitter
from .keys import validate_key_text
from .models import FILE_OPERATIONS, JobRequest, RequestError


def read_request(stream: TextIO) -> JobRequest:
    line = stream.readline()
    if not line:
        raise RequestError("expected one request")
    if stream.read().strip():
        raise RequestError("expected exactly one request")
    return JobRequest.from_json(line)


def _read_keys(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise RequestError("unable to read key file") from error


def dispatch(request: JobRequest, emit: EventEmitter) -> Optional[Dict[str, Any]]:
    if request.operation == "validateKeys":
        assert request.key_path is not None
        validation = validate_key_text(_read_keys(request.key_path))
        if not validation.syntax_valid:
            raise RequestError(
                "key validation failed: %s" % "; ".join(validation.errors)
            )
        return validation.to_payload()

    if request.operation in FILE_OPERATIONS:
        if request.key_path is None:
            raise RequestError("file operations require a keyPath")
        handler = operations.HANDLERS.get(request.operation)
        if handler is None:
            raise RequestError(
                "handler unavailable for operation: %s" % request.operation
            )
        handler(request, emit)
        return None

    raise RequestError("unsupported operation: %s" % request.operation)


def main(stdin: Optional[TextIO] = None, stdout: Optional[TextIO] = None) -> int:
    input_stream = stdin if stdin is not None else sys.stdin
    emitter = EventEmitter(stdout if stdout is not None else sys.stdout)
    job_id = ""
    try:
        request = read_request(input_stream)
        job_id = request.id
        emitter.emit(job_id, "started", "started")
        payload = dispatch(request, emitter)
        emitter.emit(job_id, "completed", "completed", payload=payload)
        return 0
    except RequestError as error:
        emitter.emit(job_id, "error", str(error))
        return 2
    except KeyboardInterrupt:
        emitter.emit(job_id, "error", "cancelled")
        return 130
    except Exception:
        emitter.emit(job_id, "engineFailure", "engine failure")
        return 1
