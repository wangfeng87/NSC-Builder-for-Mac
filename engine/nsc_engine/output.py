from pathlib import Path
from typing import AbstractSet


def collision_safe_path(desired: Path, reserved: AbstractSet[Path]) -> Path:
    if desired not in reserved and not desired.exists():
        return desired

    index = 2
    while True:
        candidate = desired.with_name(
            "%s (%d)%s" % (desired.stem, index, desired.suffix)
        )
        if candidate not in reserved and not candidate.exists():
            return candidate
        index += 1
