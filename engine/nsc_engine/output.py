import os
from pathlib import Path
from typing import AbstractSet


def _normalized_path(path: Path) -> str:
    return os.path.normpath(os.fspath(path)).casefold()


def collision_safe_path(desired: Path, reserved: AbstractSet[Path]) -> Path:
    reserved_paths = {_normalized_path(path) for path in reserved}

    def is_occupied(path: Path) -> bool:
        return os.path.lexists(path) or _normalized_path(path) in reserved_paths

    if not is_occupied(desired):
        return desired

    index = 2
    while True:
        candidate = desired.with_name(
            "%s (%d)%s" % (desired.stem, index, desired.suffix)
        )
        if not is_occupied(candidate):
            return candidate
        index += 1
