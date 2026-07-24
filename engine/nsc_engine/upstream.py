"""Run pinned squirrel.py in an isolated child process."""

import os
import subprocess
import time
from pathlib import Path
from typing import Callable, List, Optional
import shutil

import sys

def _resolve_vendor_ztools() -> Path:
    # PyInstaller frozen: vendor is inside _internal
    if getattr(sys, "frozen", False):
        internal = Path(sys.executable).parent / "_internal"
        candidate = internal / "Vendor" / "NSCBuilder" / "py" / "ztools"
        if candidate.is_dir():
            return candidate
    # Development: relative to this file
    repo_root = Path(__file__).resolve().parents[2]
    candidate = repo_root / "Vendor" / "NSCBuilder" / "py" / "ztools"
    if candidate.is_dir():
        return candidate
    raise FileNotFoundError("Cannot find vendor ztools directory")

def _find_python_for_squirrel() -> str:
    """Return a Python interpreter that can import squirrel.py dependencies.

    When the engine is frozen (PyInstaller onedir), ``sys.executable`` is the
    frozen binary which does not carry third-party packages.  We look for a
    bundled venv first, then fall back to the system Python.
    """
    if getattr(sys, "frozen", False):
        # PyInstaller onedir: Resources/Engine/venv/bin/python3
        bundled_venv = Path(sys.executable).resolve().parent / "venv" / "bin" / "python3"
        if bundled_venv.is_file():
            return os.fspath(bundled_venv)
        # Fallback: try system Python
        for candidate in ["/usr/bin/python3", "/usr/local/bin/python3"]:
            if os.path.isfile(candidate):
                return candidate
    return sys.executable


_SOURCE_DIR = _resolve_vendor_ztools()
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
    progress_callback: Optional[Callable[[int], None]] = None,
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
    if getattr(sys, "frozen", False):
        framework_home = (
            Path(sys.executable).resolve().parent
            / "_internal" / "Python3.framework" / "Versions" / "3.9"
        )
        if framework_home.is_dir():
            env["PYTHONHOME"] = os.fspath(framework_home)
    paths = [
        os.fspath(_SOURCE_DIR),
        os.path.join(_SOURCE_DIR, "lib"),
        os.path.join(_SOURCE_DIR, "Fs"),
        os.path.join(_SOURCE_DIR, "nutFs"),
    ]
    env["PYTHONPATH"] = os.pathsep.join(paths)

    cmd = [_find_python_for_squirrel(), os.fspath(_SQUIRREL), *filtered]

    # NXKeys.ProdKeys() is instantiated at module import time and looks for
    # keys.txt in the current working directory.  Copy the real key file so
    # the import succeeds.
    shutil.copy2(os.fspath(key_path), work_dir / "keys.txt")

    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=work_dir,
        env=env,
    )
    started = time.monotonic()
    last_size = -1
    while process.poll() is None:
        if time.monotonic() - started > timeout_s:
            process.kill()
            process.communicate()
            raise subprocess.TimeoutExpired(cmd, timeout_s)
        if progress_callback is not None:
            size = sum(
                path.stat().st_size
                for path in work_dir.rglob("*")
                if path.is_file() and path.suffix.lower() not in {".txt", ".json"}
            )
            if size != last_size:
                progress_callback(size)
                last_size = size
        time.sleep(0.4)
    stdout, stderr = process.communicate()
    return subprocess.CompletedProcess(cmd, process.returncode, stdout, stderr)
