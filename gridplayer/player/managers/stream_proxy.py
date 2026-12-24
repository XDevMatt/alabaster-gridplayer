from gridplayer.models.stream import Stream
from gridplayer.player.managers.base import ManagerBase


class StreamProxyManager(ManagerBase):
    @property
    def stream_proxy(self):
        """The localhost HTTP listener is no longer started."""

        return None

    @property
    def commands(self):
        return {
            "add_stream": self.cmd_add_stream,
            "stream_failure": self.cmd_stream_failure,
        }

    def cmd_add_stream(self, stream: Stream) -> str:
        """Return the media URL. A ThreadingHTTPServer is not started."""

        return stream.url

    def cmd_stream_failure(self, url: str):
        """What the stream behind a URL of the proxy's last could not be
        fetched for, None for nothing; never starting the proxy to say."""

        return None
