"""Isolated job workspaces and output commitment."""

import os
import shutil
import signal
import tempfile
from pathlib import Path
from typing import Optional

_cancelled = False


def _signal_handler(signum: int, frame: object) -> None:
    global _cancelled
    _cancelled = True


signal.signal(signal.SIGTERM, _signal_handler)


def is_cancelled() -> bool:
    return _cancelled


class JobWorkspace:
    """A temporary directory for one job invocation."""

    def __init__(self, job_id: str) -> None:
        self._job_id = job_id
        self._tmp: Optional[tempfile.TemporaryDirectory[str]] = None
        self._path: Optional[Path] = None

    def __enter__(self) -> Path:
        self._tmp = tempfile.TemporaryDirectory(
            prefix="%s-" % self._job_id, dir=tempfile.gettempdir()
        )
        self._path = Path(self._tmp.name)
        return self._path

    def __exit__(
        self, exc_type: object, exc_val: object, exc_tb: object
    ) -> None:
        if self._tmp is not None:
            self._tmp.cleanup()

    @property
    def path(self) -> Optional[Path]:
        return self._path


def commit_output(source: Path, destination: Path) -> None:
    """Atomically move a single file to its final location.

    Raises FileNotFoundError if *source* does not exist and OSError on
    other I/O failures.  The caller is responsible for guarding against
    unintended overwrites via :func:`nsc_engine.output.collision_safe_path`.
    """
    if not source.is_file():
        raise FileNotFoundError(source)
    shutil.move(os.fspath(source), os.fspath(destination))
