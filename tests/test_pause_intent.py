"""Pause asked for while a cell is loading, or kept across the next file."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PyQt5.QtWidgets import QApplication

from gridplayer.models.video import Video
from gridplayer.params.static import VideoInitialState
from gridplayer.widgets.video_block import VideoBlock
from gridplayer.widgets.video_block_navigation import NavigationControl


@pytest.fixture(scope="module", autouse=True)
def _qapp():
    return QApplication.instance() or QApplication([])


class _LoadingCell:
    def __init__(self, *, paused=False):
        self.video_params = Video(
            uri="http://example.com/a.mp4",
            playback_state=(
                VideoInitialState.PAUSED if paused else VideoInitialState.PLAYING
            ),
        )
        self.is_video_initialized = False
        self.video_driver = None
        self._is_state_change_in_progress = False
        self._pending_pause = None
        self._pause_moving_to = False
        self._load_and_play = Mock()
        self._start_load = Mock()
        self.is_paused_change = Mock()
        self.is_stopped_change = Mock()
        self.autoFillBackground = Mock(return_value=False)
        self._sync_cell_background = Mock()
        self.is_stopped = False
        self.show_overlay = Mock()
        self.update = Mock()

    @property
    def is_pause_wanted(self):
        return VideoBlock.is_pause_wanted.fget(self)

    def _set_playback_state(self, state):
        VideoBlock._set_playback_state(self, state)

    def _keep_pause_intent(self):
        VideoBlock._keep_pause_intent(self)

    def set_pause(self, paused):
        VideoBlock.set_pause(self, paused)


def _loading_cell(*, paused=False):
    return _LoadingCell(paused=paused)


def test_pause_while_loading_is_kept_on_the_cell():
    cell = _loading_cell()

    cell.set_pause(True)

    assert cell._pending_pause is True
    assert cell.video_params.playback_state is VideoInitialState.PAUSED
    assert cell.is_pause_wanted is True
    cell._load_and_play.assert_not_called()


def test_play_while_loading_starts_the_load_if_it_has_not():
    cell = _loading_cell(paused=True)

    cell.set_pause(False)

    assert cell._pending_pause is False
    assert cell.video_params.playback_state is VideoInitialState.PLAYING
    cell._start_load.assert_called_once()


def test_destroying_the_driver_keeps_a_pause_asked_for_while_loading():
    cell = _loading_cell()
    cell.set_pause(True)
    cell._in_progress_timer = Mock()
    cell.sponsorblock = Mock()
    cell.chapters = Mock()
    cell._release_video_driver = Mock()
    cell._seek_target = 1
    cell._seek_behind = 1

    VideoBlock._destroy_video_driver(cell)

    assert cell.video_params.playback_state is VideoInitialState.PAUSED
    assert cell._pending_pause is None


def test_the_next_file_stays_paused_when_the_cell_was_paused(tmp_path):
    first = tmp_path / "a.mp4"
    second = tmp_path / "b.mp4"
    first.touch()
    second.touch()
    block = Mock()
    block.is_local_file = True
    block.video_params = Video(uri=first, playback_state=VideoInitialState.PAUSED)
    block.is_video_initialized = True
    block.is_pause_wanted = True
    block.is_closing = False
    block.navigation = NavigationControl(block)

    block.navigation.switch_to(second)

    assert block.video_params.uri == second
    assert block.video_params.playback_state is VideoInitialState.PAUSED
    block.set_video.assert_called_once_with(block.video_params)


def test_the_next_file_plays_when_the_cell_was_playing(tmp_path):
    first = tmp_path / "a.mp4"
    second = tmp_path / "b.mp4"
    first.touch()
    second.touch()
    block = Mock()
    block.is_local_file = True
    block.video_params = Video(uri=first, playback_state=VideoInitialState.PLAYING)
    block.is_video_initialized = True
    block.is_pause_wanted = False
    block.is_closing = False
    block.navigation = NavigationControl(block)

    block.navigation.switch_to(second)

    assert block.video_params.playback_state is VideoInitialState.PLAYING


def test_kept_pause_is_sent_once_the_video_is_ready():
    cell = SimpleNamespace(
        video_params=Video(
            uri="http://example.com/a.mp4",
            playback_state=VideoInitialState.PAUSED,
        ),
        is_video_initialized=True,
        _pending_pause=True,
        _pause_moving_to=True,
        _is_state_change_in_progress=False,
        video_driver=Mock(),
        is_paused_change=Mock(),
        is_stopped_change=Mock(),
        autoFillBackground=Mock(return_value=False),
        _sync_cell_background=Mock(),
        is_stopped=False,
        show_overlay=Mock(),
        update=Mock(),
        set_pause=Mock(),
    )
    cell.is_pause_wanted = VideoBlock.is_pause_wanted.fget(cell)
    cell._set_playback_state = lambda state: VideoBlock._set_playback_state(cell, state)

    VideoBlock._apply_kept_pause(cell)

    cell.video_driver.set_pause.assert_called_once_with(True)
    assert cell._pending_pause is None
    assert cell.video_params.playback_state is VideoInitialState.PAUSED
