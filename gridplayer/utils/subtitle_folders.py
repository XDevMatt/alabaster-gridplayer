"""Where to look for subtitle files that are not next to a video."""

from __future__ import annotations

from pathlib import Path


def default_subtitle_search_folders() -> list[str]:
    """The user's Downloads folder, when the system names one.

    An empty list means only the video's own folder is searched. The path is
    worked out at runtime and never hard-coded.
    """

    path = ""
    try:
        from PyQt5.QtCore import QStandardPaths

        path = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
    except Exception:
        path = ""

    if not path:
        fallback = Path.home() / "Downloads"
        if fallback.is_dir():
            path = str(fallback)

    return [path] if path else []
