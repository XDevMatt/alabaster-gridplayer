import os
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Annotated

from pydantic import AfterValidator, FilePath

from gridplayer.utils.misc import is_remote_share

URL_ALLOWED_SCHEMES = {"http", "https", "rtp", "rtsp", "rtmp", "udp", "mms", "mmsh"}
URL_MAX_LENGTH = 2083

# file://localhost is this computer. Any other host is a share.
_LOCAL_FILE_HOSTS = frozenset(("localhost", "127.0.0.1", "::1"))


def must_be_absolute(p: Path) -> Path:
    if not p.is_absolute():
        raise ValueError("path must be absolute")
    return p


class UnplayableUri(ValueError):
    """A playlist or list entry that is not opened.

    Raised before the path is looked at: a share on another computer, or a
    link whose scheme is not one a cell plays.
    """


def parse_uri(uri: str, base_dir: Path | None = None):
    """A local path, or a link in URL_ALLOWED_SCHEMES.

    ``file://`` with no host, or with localhost, is a local path. A remote
    share (``\\\\host\\share``, ``//host/...``, ``file://host/...``) and any
    other scheme, including ``smb://``, is refused. A drive letter is a
    local path.
    """

    if not isinstance(uri, str):
        raise TypeError("uri must be a string")

    text = uri.strip()

    if text.lower().startswith("file:"):
        return _local_file_url(text)

    if is_remote_share(text):
        raise UnplayableUri("remote share")

    if "://" in text:
        scheme = text.split("://", 1)[0].lower()
        if scheme in URL_ALLOWED_SCHEMES:
            return text
        raise UnplayableUri("scheme")

    path = Path(text)

    if not path.is_absolute() and base_dir is not None:
        # A relative name beside a playlist that itself lives on a share
        # would be that share. Refuse it before the path is joined or looked at.
        if is_remote_share(os.fspath(base_dir)):
            raise UnplayableUri("remote share")
        # Collapse ".." without resolve(), so symlinks stay portable.
        path = Path(os.path.normpath(base_dir.absolute() / path))
    else:
        path = path.absolute()

    if is_remote_share(os.fspath(path)):
        raise UnplayableUri("remote share")

    return path


def _local_file_url(text: str) -> Path:
    """A file:// URL on this computer. A host that is not this computer is
    refused, and no UNC path is built."""

    try:
        parsed = urllib.parse.urlparse(text)
    except ValueError as e:
        raise UnplayableUri("bad file url") from e

    host = (parsed.hostname or "").lower()

    if host and host not in _LOCAL_FILE_HOSTS:
        raise UnplayableUri("remote file")

    # file:////./UNC/... has an empty host and a path that is still a share
    if is_remote_share(parsed.path) or is_remote_share(
        urllib.parse.unquote(parsed.path)
    ):
        raise UnplayableUri("remote file")

    path = urllib.request.url2pathname(parsed.path)

    if not path:
        raise UnplayableUri("empty file url")

    result = Path(path)

    if is_remote_share(os.fspath(result)):
        raise UnplayableUri("remote file")

    return result


def relativize_uri(uri: Path | str, base_dir: Path) -> str:
    try:
        return Path(
            os.path.relpath(Path(uri).absolute(), base_dir.absolute())
        ).as_posix()
    except ValueError:
        return str(uri)


AbsoluteFilePath = Annotated[FilePath, AfterValidator(must_be_absolute)]


VideoURI = str | AbsoluteFilePath
