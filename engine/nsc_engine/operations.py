"""Dispatch NSC processing operations against the upstream engine."""

import os
import shutil
from pathlib import Path
from typing import Callable, List, Optional, Set

from .events import EventEmitter
from .models import JobRequest
from .output import collision_safe_path
from .upstream import run as _run_upstream
from .workspace import JobWorkspace, commit_output, is_cancelled

OperationHandler = Callable[[JobRequest, EventEmitter], Optional[Path]]


def _check_cancelled() -> None:
    if is_cancelled():
        raise KeyboardInterrupt


_SKIP_SUFFIXES = frozenset({".txt", ".json", ".py", ".pyc"})

def _find_output(work: Path) -> Path:
    """Find the first significant output file within *work* (deeply).

    Skips helper files such as file lists (``.txt``) and metadata.
    Raises FileNotFoundError if nothing eligible is found.
    """
    for dirpath_str, _dirnames, filenames in os.walk(work):
        for filename in filenames:
            candidate = Path(dirpath_str) / filename
            suffix = candidate.suffix.lower()
            if candidate.is_file() and suffix not in _SKIP_SUFFIXES:
                return candidate
    raise FileNotFoundError("no output produced inside %s" % work)


def handle_inspect(request: JobRequest, emit: EventEmitter) -> Optional[Path]:
    input_path = request.inputs[0]
    emit.emit(request.id, "inspect", "正在读取文件信息…")
    _check_cancelled()

    result = _run_upstream(
        ["--ADVfilelist", str(input_path)],
        key_path=request.key_path,
        work_dir=input_path.parent,
        timeout_s=300,
    )
    if result.returncode != 0:
        raise RuntimeError("upstream inspect failed:\n%s" % result.stderr[-2000:])
    emit.emit(request.id, "completed", "文件信息读取完成", payload={"detail": result.stdout})
    return None


def handle_verify(request: JobRequest, emit: EventEmitter) -> Optional[Path]:
    input_path = request.inputs[0]
    emit.emit(request.id, "verify", "正在校验文件…")
    _check_cancelled()

    result = _run_upstream(
        ["--verify", str(input_path), "-vt", "full"],
        key_path=request.key_path,
        work_dir=input_path.parent,
        timeout_s=600,
    )
    ok = result.returncode == 0
    emit.emit(
        request.id,
        "completed",
        "校验完成" if ok else "校验发现异常",
        payload={
            "valid": ok,
            "path": str(input_path),
            "detail": result.stdout[-2000:],
        },
    )
    return None


def handle_rename(request: JobRequest, emit: EventEmitter) -> Optional[Path]:
    with JobWorkspace(request.id) as work:
        emit.emit(request.id, "rename", "正在读取元数据…")
        _check_cancelled()

        for p in request.inputs:
            dest = work / p.name
            shutil.copy2(p, dest)

        list_file = work / "filelist.txt"
        list_file.write_text(
            "\n".join(str(work / p.name) for p in request.inputs), encoding="utf-8"
        )

        _run_upstream(
            [
                "-renf",
                "single",
                "-tfile",
                str(list_file),
                "-t",
                "nsp",
                "xci",
                "nsx",
                "nsz",
                "xcz",
                "-renm",
                "force",
            ],
            key_path=request.key_path,
            work_dir=work,
            timeout_s=600,
        )

        for p in request.inputs:
            renamed = work / p.name
            if renamed.is_file():
                source_dir = p.parent
                desired = source_dir / p.name
                safe = collision_safe_path(desired, {p})
                commit_output(renamed, safe)
                emit.emit(request.id, "completed", "重命名完成", payload={"path": str(safe)})

        return None


def handle_convert(request: JobRequest, emit: EventEmitter) -> Optional[Path]:
    input_path = request.inputs[0]
    target = request.destination_format or "xci"
    emit.emit(request.id, "convert", "正在转换…")
    _check_cancelled()

    with JobWorkspace(request.id) as work:
        input_size = max(input_path.stat().st_size, 1)
        last_progress = [-1]

        def report_build(bytes_written: int) -> None:
            progress = min(0.88, bytes_written / input_size * 0.88)
            percent = int(progress * 100)
            if percent != last_progress[0]:
                last_progress[0] = percent
                emit.emit(request.id, "convert", "正在生成输出文件…", progress=progress)

        result = _run_upstream(
            ["-dc", str(input_path), "-t", target, "-o", str(work)],
            key_path=request.key_path,
            work_dir=work,
            timeout_s=3600,
            progress_callback=report_build,
        )
        if result.returncode != 0:
            raise RuntimeError(
                "convert failed (rc=%d):\nSTDOUT: %s\nSTDERR: %s"
                % (result.returncode, result.stdout[-2000:], result.stderr[-2000:])
            )
        output = _find_output(work)
        source_dir = input_path.parent
        new_suffix = ".xci" if target == "xci" else ".nsp"
        desired = source_dir / (input_path.stem + new_suffix)
        safe = collision_safe_path(desired, {input_path})
        commit_output(
            output,
            safe,
            lambda copied, total: emit.emit(
                request.id,
                "convert",
                "正在保存输出文件…",
                progress=0.88 + (copied / max(total, 1)) * 0.12,
            ),
        )
        emit.emit(request.id, "completed", "转换完成", payload={"path": str(safe)})
        return safe


def handle_pack(request: JobRequest, emit: EventEmitter) -> Optional[Path]:
    target = request.destination_format or "xci"
    emit.emit(request.id, "pack", "正在打包 %s…" % target.upper())
    _check_cancelled()

    with JobWorkspace(request.id) as work:
        input_size = max(sum(path.stat().st_size for path in request.inputs), 1)
        last_progress = [-1]

        def report_build(bytes_written: int) -> None:
            progress = min(0.88, bytes_written / input_size * 0.88)
            percent = int(progress * 100)
            if percent != last_progress[0]:
                last_progress[0] = percent
                emit.emit(request.id, "pack", "正在生成 XCI 文件…", progress=progress)

        list_file = work / "packlist.txt"
        list_file.write_text(
            "\n".join(str(p) for p in request.inputs), encoding="utf-8"
        )

        result = _run_upstream(
            [
                "-dmul",
                "calculate",
                "-t",
                target,
                "-o",
                str(work),
                "-tfile",
                str(list_file),
            ],
            key_path=request.key_path,
            work_dir=work,
            timeout_s=3600,
            progress_callback=report_build,
        )
        if result.returncode != 0:
            raise RuntimeError(
                "pack failed (rc=%d):\nSTDOUT: %s\nSTDERR: %s"
                % (result.returncode, result.stdout[-2000:], result.stderr[-2000:])
            )
        output = _find_output(work)
        source_dir = request.inputs[0].parent
        # NSC Builder derives a useful title/version/content-count filename
        # from the package metadata. Preserve it instead of replacing it with
        # the generic "packed.xci" name.
        desired = source_dir / output.name
        safe = collision_safe_path(desired, set(request.inputs))
        commit_output(
            output,
            safe,
            lambda copied, total: emit.emit(
                request.id,
                "pack",
                "正在保存输出文件…",
                progress=0.88 + (copied / max(total, 1)) * 0.12,
            ),
        )
        emit.emit(request.id, "completed", "打包完成", payload={"path": str(safe)})
        return safe


HANDLERS: dict = {
    "inspect": handle_inspect,
    "verify": handle_verify,
    "rename": handle_rename,
    "convert": handle_convert,
    "pack": handle_pack,
}
