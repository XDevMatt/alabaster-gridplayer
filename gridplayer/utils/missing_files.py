"""Local media a playlist or snapshot names that is not on disk.

Playlists keep the absolute paths they were saved with. A missing file is
reported as that path; nothing here looks for a replacement or rewrites
the path as a relative one.
"""

from pathlib import Path

from gridplayer.models.playlist import Playlist


def missing_media_paths(playlist: Playlist) -> list[Path]:
    """Absolute paths of local files the playlist or its snapshots name
    that are not there, in the order they first appear, each once."""

    missing: list[Path] = []
    seen: set[Path] = set()

    for video in playlist.videos or []:
        _keep_if_missing(video.uri, missing, seen)

    for snapshot in (playlist.snapshots or {}).values():
        for video in snapshot.videos:
            _keep_if_missing(video.uri, missing, seen)

    return missing


def _keep_if_missing(uri, missing: list[Path], seen: set[Path]) -> None:
    if not isinstance(uri, Path) or not uri.is_absolute():
        return

    if uri in seen or uri.is_file():
        return

    seen.add(uri)
    missing.append(uri)
