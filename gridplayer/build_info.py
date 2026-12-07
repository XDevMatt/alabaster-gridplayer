"""Version string Alabaster.exe --version prints.

A frozen build reads version from BUILD.json beside the executable, which
the packager copies from gridplayer/BUILD.json. A source run uses
__fork_version__.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from gridplayer.version import __fork_version__


def version_from_build_json(path: Path) -> str | None:
    """Return the version field, or None when the file is missing or unusable."""

    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    version = data.get("version") if isinstance(data, dict) else None
    if not isinstance(version, str) or not version.strip():
        return None
    return version.strip()


def installed_build_json() -> Path | None:
    """BUILD.json next to a frozen Alabaster.exe."""

    if not getattr(sys, "frozen", False):
        return None
    return Path(sys.executable).resolve().parent / "BUILD.json"


def reported_version() -> str:
    path = installed_build_json()
    if path is not None:
        version = version_from_build_json(path)
        if version:
            return version
    return __fork_version__
