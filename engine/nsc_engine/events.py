"""Compact NDJSON event emission."""

import json
import math
from typing import Any, Dict, Optional, TextIO


class EventEmitter:
    def __init__(self, stream: TextIO) -> None:
        self._stream = stream

    def emit(
        self,
        job_id: str,
        kind: str,
        message: str,
        progress: Optional[float] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        event = {"jobID": job_id, "kind": kind, "message": message}
        if progress is not None:
            if not math.isfinite(progress):
                raise ValueError("progress must be finite")
            event["progress"] = progress
        if payload is not None:
            event["payload"] = payload
        encoded = json.dumps(event, separators=(",", ":"), allow_nan=False)
        self._stream.write(encoded + "\n")
        self._stream.flush()
