"""Run pinned squirrel.py in an isolated child process."""

import os
import subprocess
from pathlib import Path
from typing import List, Optional

_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
_SOURCE_DIR = _REPOSITORY_ROOT / "Vendor" / "NSCBuilder" / "py" / "ztools"
_SQUIRREL = _SOURCE_DIR / "squirrel.py"

_ALLOWED_COMMANDS = frozenset(
    {
        "--ADVfilelist",
        "--verify",
        "--renameftxt",
        "-renf",
        "-dc",
        "-dmul",
        "-tfile",
        "-t",
        "-o",
        "-renm",
        "-roma",
        "-nover",
        "-oaid",
        "-addl",
        "-dlcrn",
        "-cltg",
        "-tgtype",
        "-vt",
        "-threads",
    }
)

_BLOCKED_COMMANDS = frozenset(
    {
        "--compress",
        "-cpr",
        "--decompress",
        "-dcpr",
        "--remove-title-rights",
        "--RTRNCA_h_nsp",
        "--RTRNCA_h_tick",
        "--set_masterkey",
        "--mtp_eval_link",
        "-lib_call",
        "--library_call",
        "--loop",
        "--pararell",
        "-verDB",
        "--verificationDB",
        "-preverify",
        "--preverification",
        "-xarg",
        "--explicit_argument",
        "-pos",
        "--position",
        "-ninst",
        "--n_instances",
        "-dev_env",
        "--dev_environment",
        "-act",
        "--action",
    }
)


def _filter_args(args: List[str]) -> List[str]:
    """Reject blocked flags and ensure every flag is known."""
    i = 0
    while i < len(args):
        arg = args[i]
        if arg.startswith("--") or arg.startswith("-"):
            if arg in _BLOCKED_COMMANDS:
                raise ValueError("blocked engine flag: %s" % arg)
            if arg not in _ALLOWED_COMMANDS:
                raise ValueError("unsupported engine flag: %s" % arg)
        i += 1
    return args


def run(
    args: List[str],
    key_path: Path,
    work_dir: Path,
    timeout_s: int = 3600,
) -> subprocess.CompletedProcess:
    """Invoke squirrel.py with the given arguments.

    *args* must only contain flags listed in ``_ALLOWED_COMMANDS`` and
    absolute file paths.
    """
    filtered = _filter_args(args)

    env = os.environ.copy()
    env["NSCB_KEYS_PATH"] = os.fspath(key_path)
    env["NSCB_WORK_DIR"] = os.fspath(work_dir)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONPATH"] = os.fspath(_SOURCE_DIR)

    cmd = [os.fspath(_SQUIRREL), *filtered]

    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout_s,
        cwd=work_dir,
        env=env,
    )
