"""A copy of a playlist saved because quitting was not answered.

The original file is never the destination. A name that is already taken
gets a number, so nothing already on disk is replaced.
"""

from datetime import datetime
from pathlib import Path


def unsaved_copy_path(original: Path, when: datetime) -> Path:
    """`name (unsaved MM-DD HHMM).gpls` beside original.

    `when` is local time. If that file is already there, or it is the
    original itself, the name gains a number: `name (unsaved MM-DD HHMM 2).gpls`.
    """

    stamp = when.strftime("%m-%d %H%M")
    directory = original.parent
    stem = original.stem
    original_path = original.resolve()

    def named(suffix: str) -> Path:
        return directory / f"{stem} (unsaved {stamp}{suffix}).gpls"

    path = named("")
    number = 2
    while path.resolve() == original_path or path.exists():
        path = named(f" {number}")
        number += 1

    return path
