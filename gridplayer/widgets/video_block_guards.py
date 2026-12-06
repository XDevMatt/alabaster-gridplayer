"""Commands of a VideoBlock that only make sense for some videos, left
undone, quietly, for the rest.

A block already closed (its Qt side deleted while a key or timer still
pointed at it) gets nothing done either, only a line in the log.
"""

import functools
import logging

from PyQt5 import sip

_log = logging.getLogger(__name__)


class VideoBlockPart:
    """A part of a VideoBlock taken out into an object of its own, its
    commands reached as "part.command" (see ActiveBlockManager.cmd_active).

    The guards below ask the block it belongs to.
    """

    def __init__(self, block):
        self._block = block


def _block_of(obj):
    return obj._block if isinstance(obj, VideoBlockPart) else obj


def _is_gone(block, func):
    # only a Qt object can have been deleted under its Python side; anything
    # else (a test's stand-in, even one specced as a VideoBlock) is never gone
    if issubclass(type(block), sip.simplewrapper) and sip.isdeleted(block):
        _log.debug("Skipped %s: video block already closed", func.__qualname__)
        return True
    return False


def only_alive(func):
    """For a part's slot on a signal shared by every cell, such as the
    lists' changed: the part outlives its block's Qt side, its connection
    with it, and the next emit reached a closed cell. Seen twice on
    12-01-2026 as "wrapped C/C++ object of type VideoBlock has been
    deleted", each time closing the whole app."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        block = _block_of(args[0])
        if _is_gone(block, func):
            return None
        return func(*args, **kwargs)

    return wrapper


def only_initialized(func):
    def wrapper(*args, **kwargs):
        block = _block_of(args[0])
        if _is_gone(block, func):
            return None
        if not block.is_video_initialized:
            return None
        return func(*args, **kwargs)

    return wrapper


def only_seekable(func):
    def wrapper(*args, **kwargs):
        block = _block_of(args[0])
        if _is_gone(block, func):
            return None
        if block.is_live:
            return None
        return func(*args, **kwargs)

    return wrapper


def only_with_video_tacks(func):
    def wrapper(*args, **kwargs):
        block = _block_of(args[0])
        if _is_gone(block, func):
            return None
        if not block.video_tracks:
            return None
        return func(*args, **kwargs)

    return wrapper


def only_live(func):
    def wrapper(*args, **kwargs):
        block = _block_of(args[0])
        if _is_gone(block, func):
            return None
        if not block.is_live:
            return None
        return func(*args, **kwargs)

    return wrapper


def only_local_file(func):
    def wrapper(*args, **kwargs):
        block = _block_of(args[0])
        if _is_gone(block, func):
            return None
        if not block.is_local_file:
            return None
        return func(*args, **kwargs)

    return wrapper


def only_navigable(func):
    """Only for a video with others to go on to: the files of its folder, or
    the items of its list, links among them."""

    def wrapper(*args, **kwargs):
        block = _block_of(args[0])
        if _is_gone(block, func):
            return None
        if not block.is_navigable:
            return None
        return func(*args, **kwargs)

    return wrapper


def only_streamable(func):
    def wrapper(*args, **kwargs):
        block = _block_of(args[0])
        if _is_gone(block, func):
            return None
        if not block.streams:
            return None
        return func(*args, **kwargs)

    return wrapper
