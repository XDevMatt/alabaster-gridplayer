from collections.abc import Iterable
from pathlib import Path
from typing import Generic, TypeVar

from gridplayer.models.video_uri import UnplayableUri, VideoURI, parse_uri

T = TypeVar("T")

IN_PATH = str | Path


class RecentList(Generic[T]):
    def __init__(self):
        self._list: list[T] = []

    def __bool__(self) -> bool:
        return bool(self._list)

    def __iter__(self) -> Iterable[T]:
        return iter(self._list)

    def __len__(self):
        return len(self._list)

    def add(self, items: list[T]) -> None:
        for item in reversed(items):
            if item in self._list:
                self._list.remove(item)
            self._list.insert(0, item)

    def truncate(self, limit: int) -> None:
        if len(self._list) > limit:
            self._list = self._list[:limit]


def _recent_uri(uri):
    try:
        return parse_uri(str(uri))
    except UnplayableUri:
        return None


class RecentListVideos(RecentList[VideoURI]):
    def __init__(self, uris: list[VideoURI] | None = None):
        super().__init__()

        if not uris:
            return

        for uri in uris:
            parsed = _recent_uri(uri)
            if parsed is not None:
                self._list.append(parsed)


class RecentListPlaylists(RecentList[Path]):
    def __init__(self, paths: list[IN_PATH] | None = None):
        super().__init__()

        if not paths:
            return

        for path in paths:
            self._list.append(Path(path))
