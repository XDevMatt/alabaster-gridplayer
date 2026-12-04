"""The crashes in the 12-01/12-02-2026 logs of the portable build.

- A load step that came back after the player was released, on the
  single-process driver Matt uses (vlc_hw_sp): "'NoneType' object has no
  attribute 'video_get_size'", three times.
- A list edit reaching a cell already closed: "wrapped C/C++ object of
  type VideoBlock has been deleted", twice.

Each was unhandled, and an unhandled exception closes the app.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from PyQt5.QtWidgets import QWidget

from gridplayer.vlc_player.player_base import only_unreleased_load_step
from gridplayer.widgets.video_block_guards import VideoBlockPart, only_alive


@pytest.fixture
def qapp():
    from PyQt5.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


class _Steps:
    def __init__(self):
        self._log = MagicMock()
        self._is_released = False
        self._media_player = MagicMock()
        self.ran = []

    @only_unreleased_load_step
    def step(self):
        self.ran.append("step")
        return "done"

    @only_unreleased_load_step
    def step_released_midway(self):
        # cleanup on the player thread lets go of the players meanwhile
        self._is_released = True
        self._media_player = None
        return self._media_player.video_get_size()

    @only_unreleased_load_step
    def step_that_breaks(self):
        raise AttributeError("a real bug, not the release")


def test_a_step_runs_on_a_live_player():
    steps = _Steps()

    assert steps.step() == "done"
    assert steps.ran == ["step"]


def test_a_step_after_the_release_is_dropped():
    steps = _Steps()
    steps._is_released = True

    assert steps.step() is None
    assert steps.ran == []


def test_a_step_with_no_player_left_is_dropped():
    steps = _Steps()
    steps._media_player = None

    assert steps.step() is None
    assert steps.ran == []


def test_a_step_the_release_breaks_half_way_is_not_an_error():
    steps = _Steps()

    assert steps.step_released_midway() is None


def test_a_step_that_breaks_on_its_own_still_raises():
    steps = _Steps()

    with pytest.raises(AttributeError, match="a real bug"):
        steps.step_that_breaks()


@pytest.mark.parametrize(
    "step",
    [
        "load_video_st2_set_media",
        "load_video_st3_extract_media_track",
        "load_video_st4_loaded",
    ],
)
def test_a_real_load_step_after_the_release_does_nothing(step):
    from gridplayer.vlc_player.player_base_threaded import VlcPlayerThreaded

    player = VlcPlayerThreaded(vlc_instance=None)
    player._media_player = MagicMock()
    player._media_input_vlc = MagicMock()
    player.cleanup()

    # called straight, as the single-process drivers' queued signals do
    assert getattr(player, step)() is None


class _Part(VideoBlockPart):
    def __init__(self, block):
        super().__init__(block)
        self.ran = []

    @only_alive
    def on_shared_signal(self, list_id):
        self.ran.append(list_id)
        self._block.windowTitle()


def test_a_part_of_a_live_cell_still_hears_the_signal(qapp):
    block = QWidget()
    part = _Part(block)

    part.on_shared_signal("list-1")

    assert part.ran == ["list-1"]


def test_a_part_of_a_closed_cell_ignores_the_signal(qapp):
    from PyQt5 import sip

    block = QWidget()
    part = _Part(block)
    sip.delete(block)

    part.on_shared_signal("list-1")

    assert part.ran == []


def test_the_list_slots_of_a_cell_are_guarded():
    from gridplayer.widgets.video_block_navigation import NavigationControl
    from gridplayer.widgets.video_block_status import StatusControl

    for method in (
        NavigationControl._list_changed,
        NavigationControl._on_list_reading,
        StatusControl.on_waiting_progress,
    ):
        assert hasattr(method, "__wrapped__"), method.__qualname__


def test_an_error_in_the_log_names_the_file():
    from gridplayer.vlc_player.player_base_threaded import VlcPlayerThreaded

    player = VlcPlayerThreaded(vlc_instance=None)
    player.media_input = SimpleNamespace(uri=r"C:\videos\clip one.mp4")
    player._log = MagicMock()

    player.error("Video stopped before initialization")

    player._log.error.assert_called_once_with(
        "Video stopped before initialization: clip one.mp4"
    )


def test_an_error_in_the_log_leaves_a_links_query_out():
    from gridplayer.vlc_player.player_base_threaded import VlcPlayerThreaded

    player = VlcPlayerThreaded(vlc_instance=None)
    player.media_input = SimpleNamespace(uri="https://host/v/a.mp4?token=secret")
    player._log = MagicMock()

    player.error("Player error")

    assert "secret" not in player._log.error.call_args[0][0]
    assert "a.mp4" in player._log.error.call_args[0][0]
