import logging
from abc import ABC, abstractmethod
from urllib.parse import urlsplit

from gridplayer.models.chapter import Chapter
from gridplayer.models.media_list import ItemDetails
from gridplayer.models.stream import (
    HashableDict,
    Stream,
    Streams,
)
from gridplayer.utils.url_resolve.static import BadURLException, ResolvedVideo
from gridplayer.utils.url_resolve.stream_detect import is_http_live_stream


class ResolverBase(ABC):
    def __init__(self, url: str, headers: dict[str, str] | None = None, progress=None):
        self._log = logging.getLogger(self.__class__.__name__)

        self.url = url

        # what the link is to be fetched with on top of the settings: the
        # user agent and referrer a channel list gives for it
        self.headers = HashableDict(headers or {})

        # told how many videos are read so far of a list the link turns out
        # to be, where the resolver can tell: ("items", count)
        self.progress = progress

    @property
    @abstractmethod
    def title(self) -> str: ...

    @property
    @abstractmethod
    def is_live(self) -> bool: ...

    @property
    @abstractmethod
    def streams(self) -> Streams: ...

    @property
    def chapters(self) -> tuple[Chapter, ...]:
        """The chapters the site lists, where the resolver can tell."""

        return ()

    @property
    def duration_ms(self) -> int:
        """How long the site says the video is, 0 where it does not say."""

        return 0

    @property
    def youtube_id(self) -> str | None:
        """The ID of a YouTube video that is not live, where the resolver can tell."""

        return None

    @property
    def details(self) -> ItemDetails | None:
        """What the site says of the video: its channel, views, when it was
        put up and its picture, where the resolver can tell."""

        return None

    @staticmethod
    @abstractmethod
    def is_able_to_handle(url) -> bool: ...

    def resolve(self) -> ResolvedVideo:
        return ResolvedVideo(
            title=self.title,
            streams=self.streams,
            is_live=self.is_live,
            chapters=self.chapters,
            duration_ms=self.duration_ms,
            youtube_id=self.youtube_id,
            details=self.details,
        )


class DirectResolver(ResolverBase):
    @property
    def title(self) -> str:
        return self.url

    @property
    def is_live(self) -> bool:
        # urllib opens file:// as a local file. A file URL is not an HTTP
        # live stream; other schemes still go through the probe and fail
        # it the way they did.
        if urlsplit(self.url).scheme.lower() == "file":
            return False

        try:
            return is_http_live_stream(self.url, session_headers=self.headers)
        except (OSError, BadURLException):
            raise BadURLException(f"Cannot open URL {self.url}")

    @property
    def streams(self) -> Streams:
        """The URL as it stands, handed to VLC. No localhost proxy."""

        return Streams({"generic": Stream(url=self.url, protocol="direct")})

    @staticmethod
    def is_able_to_handle(url: str):
        return True
