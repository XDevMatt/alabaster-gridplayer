import os
import re
import signal
from contextlib import suppress
from multiprocessing.process import active_children
from pathlib import Path

from gridplayer.params import env


def force_terminate_resource_tracker():
    # windows doesn't have resource tracker
    if env.IS_WINDOWS:
        return

    # kill resource_tracker first so it won't complain about leaked resources
    from multiprocessing.resource_tracker import _resource_tracker

    if _resource_tracker._pid is not None:
        os.kill(_resource_tracker._pid, signal.SIGKILL)


def force_terminate_children():
    for p in active_children():
        # the process manager closes the ones that exit as they do
        with suppress(ValueError):
            p.terminate()


def force_terminate_children_all():
    force_terminate_resource_tracker()
    force_terminate_children()


def force_terminate(exit_code: int = 0):
    with suppress(ValueError):
        force_terminate_children_all()
    os._exit(exit_code)


def is_url(s) -> bool:
    return bool(re.match("^[a-z]+://", s))


# \\?\C:\ and \\.\C:\ name a drive on this computer. \\.\UNC, \\?\GLOBALROOT
# and \??\ are other ways to write a share, and are not drives.
_DRIVE_PATH = re.compile(r"^[A-Za-z]:(?:\\.*)?$", re.DOTALL)


def _is_drive_path(rest: str) -> bool:
    return _DRIVE_PATH.fullmatch(rest) is not None


def is_remote_share(uri: str) -> bool:
    """A path on another computer, \\\\host\\share or //host/share.

    Looking at one has Windows log in to that host as the viewer, sending
    their password's hash to whoever runs it. A drive letter, including
    ``\\\\?\\C:\\`` and ``\\\\.\\C:\\``, is not one of these. A mapped
    drive letter is not one of these either.
    """

    path = uri.replace("/", "\\")

    # NT object manager: \??\C:\ is a drive, \??\UNC\host\share is not
    if path.startswith("\\??\\"):
        return not _is_drive_path(path[4:])

    if not path.startswith("\\\\"):
        return False

    host, sep, rest = path[2:].partition("\\")
    host = host.lower()

    # \\.\ and \\?\ are the device namespace. Only a drive letter is local.
    # UNC, GLOBALROOT, Device\Mup and a pipe are refused.
    if host in {".", "?"}:
        return not sep or not _is_drive_path(rest)

    return host not in {"localhost", "127.0.0.1", "::1"}


def local_file_is_there(path: Path) -> bool:
    """Whether a local file is there.

    A path on another computer is reported missing and not looked at.
    Looking is what sends a password hash to that computer.
    """

    if is_remote_share(os.fspath(path)):
        return False

    try:
        return path.is_file()
    except OSError:
        return False
