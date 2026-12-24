import dataclasses
from functools import partial
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from PyQt5.QtCore import QSettings
from PyQt5.QtWidgets import QApplication, QWidget

from gridplayer.models.video import Video
from gridplayer.params.static import VideoEndAction, VideoInitialState
from gridplayer.player.managers.lists import MediaListsRegistry
from gridplayer.settings import Settings
from gridplayer.vlc_player.static import (
    SEEK_ARRIVAL_MS,
    SEEK_LANDED_MOVE_MS,
    SEEK_LANDING_MS,
    MediaInput,
    SeekLanding,
    arriving_time,
    seek_landing,
)
from gridplayer.widgets.video_block import VideoBlock
from gridplayer.widgets.video_block_navigation import NavigationControl
from gridplayer.widgets.video_frame_dummy import VideoFrameDummy


@pytest.fixture(scope="module", autouse=True)
def _qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _isolated_settings(tmp_path):
    settings = Settings()
    settings.settings = QSettings(str(tmp_path / "test.ini"), QSettings.IniFormat)


def _block(mocker, **video_kwargs):
    block = mocker.Mock()
    block.video_params = Video(uri="http://example.com/a.mp4", **video_kwargs)
    # no bookmarks being edited to hold the video where it is
    block.bookmarker.is_editing = False
    block._hold_end_for_bookmarks.return_value = False
    block._step_at_end = partial(VideoBlock._step_at_end, block)
    block.is_end_a_loop = VideoBlock.is_end_a_loop.fget(block)
    return block


def test_loop_end_stop_without_explicit_loop(mocker):
    block = _block(mocker, end_action=VideoEndAction.STOP, loop_end=None)

    VideoBlock.loop_end_action(block)

    block.stop_playback.assert_called_once()
    block._loop_to_start.assert_not_called()
    block.navigation.next.assert_not_called()


def test_loop_end_close_schedules_close(mocker):
    block = _block(mocker, end_action=VideoEndAction.CLOSE, loop_end=None)
    single_shot = mocker.patch("gridplayer.widgets.video_block.QTimer.singleShot")

    VideoBlock.loop_end_action(block)

    single_shot.assert_called_once_with(0, block.close)
    block.stop_playback.assert_not_called()
    block._loop_to_start.assert_not_called()


def test_loop_end_loop_file_still_loops(mocker):
    block = _block(mocker, end_action=VideoEndAction.LOOP_FILE, loop_end=None)

    VideoBlock.loop_end_action(block)

    block._loop_to_start.assert_called_once()
    block.stop_playback.assert_not_called()


def test_loop_end_next_file(mocker):
    block = _block(mocker, end_action=VideoEndAction.NEXT_FILE, loop_end=None)

    VideoBlock.loop_end_action(block)

    block.navigation.next.assert_called_once()
    block._loop_to_start.assert_not_called()


def test_loop_end_previous_file(mocker):
    block = _block(mocker, end_action=VideoEndAction.PREVIOUS_FILE, loop_end=None)

    VideoBlock.loop_end_action(block)

    block.navigation.previous.assert_called_once()
    block.navigation.next.assert_not_called()


def test_loop_end_shuffle_file(mocker):
    block = _block(mocker, end_action=VideoEndAction.SHUFFLE_FILE, loop_end=None)

    VideoBlock.loop_end_action(block)

    block.navigation.shuffle.assert_called_once()


def test_loop_end_pause_at_start(mocker):
    block = _block(mocker, end_action=VideoEndAction.PAUSE, loop_end=None)

    VideoBlock.loop_end_action(block)

    block._pause_at_start.assert_called_once()
    block.stop_playback.assert_not_called()
    block._destroy_video_driver.assert_not_called()


def test_pause_at_start_seeks_and_pauses(mocker):
    block = mocker.Mock()
    block.loop_start = 0

    VideoBlock._pause_at_start(block)

    block._seek_loop_start.assert_called_once_with()
    block.set_pause.assert_called_once_with(True)
    block.stop_playback.assert_not_called()
    block._destroy_video_driver.assert_not_called()


def test_loop_end_stop_with_segment_still_loops(mocker):
    block = _block(mocker, end_action=VideoEndAction.STOP, loop_end=5000)

    VideoBlock.loop_end_action(block)

    block._loop_to_start.assert_called_once()
    block.stop_playback.assert_not_called()
    block.close.assert_not_called()


def test_loop_start_without_end_loops_when_stop(mocker):
    block = _block(
        mocker, end_action=VideoEndAction.STOP, loop_start=1500, loop_end=None
    )

    VideoBlock.loop_end_action(block)

    block._loop_to_start.assert_called_once()
    block.stop_playback.assert_not_called()
    block.close.assert_not_called()


def test_loop_start_without_end_loops_when_close(mocker):
    block = _block(
        mocker, end_action=VideoEndAction.CLOSE, loop_start=1500, loop_end=None
    )
    single_shot = mocker.patch("gridplayer.widgets.video_block.QTimer.singleShot")

    VideoBlock.loop_end_action(block)

    block._loop_to_start.assert_called_once()
    single_shot.assert_not_called()
    block.stop_playback.assert_not_called()


def test_stopped_overlay_uses_hide_timer(mocker):
    block = mocker.Mock()
    block._ctx.is_drag_ui = False
    block._ctx.is_disable_overlay = False
    block._ctx.is_overlay_hide_on_timeout = True
    block._ctx.overlay_timeout = 3
    block.is_stopped = True
    block.is_loading = False
    block._is_error = False
    block.status.is_kept_for_picture = False
    block.view.is_zoom_ui.return_value = False
    block.navigation.is_list_window_shown = False
    block.isVisible.return_value = True

    VideoBlock.show_overlay(block)

    block.overlay.show.assert_called_once()
    block.overlay_hide_timer.start.assert_called_once_with(3000)

    VideoBlock.hide_overlay(block)

    block.overlay.hide.assert_called_once()


def test_stop_playback_destroys_driver(mocker):
    block = mocker.Mock()
    block.video_params = Video(uri="http://example.com/a.mp4")

    VideoBlock.stop_playback(block)

    block._set_playback_state.assert_called_once_with(VideoInitialState.STOPPED)
    block._destroy_video_driver.assert_called_once()
    block.video_status.hide.assert_called_once()
    block.show_overlay.assert_called()


def test_stop_playback_resets_position_and_segment_loop(mocker):
    block = mocker.Mock()
    block.video_params = Video(
        uri="http://example.com/a.mp4",
        current_position=12345,
        loop_start=1000,
        loop_end=5000,
        is_paused=False,
    )

    VideoBlock.stop_playback(block)

    assert block.video_params.current_position == 0
    assert block.video_params.loop_start is None
    assert block.video_params.loop_end is None
    block.loop_start_change.emit.assert_called_with(0)
    block.loop_end_change.emit.assert_called_with(100.0)


def test_set_playback_state_syncs_overlay_when_already_playing(mocker):
    block = _block(mocker, playback_state=VideoInitialState.PLAYING)

    VideoBlock._set_playback_state(block, VideoInitialState.PLAYING)

    block.is_paused_change.emit.assert_called_once_with(False)
    block.is_stopped_change.emit.assert_not_called()
    block.show_overlay.assert_not_called()


def test_set_playback_state_syncs_overlay_when_already_stopped(mocker):
    block = _block(mocker, playback_state=VideoInitialState.STOPPED)

    VideoBlock._set_playback_state(block, VideoInitialState.STOPPED)

    block.is_paused_change.emit.assert_called_once_with(True)
    block.is_stopped_change.emit.assert_called_once_with(True)
    block.show_overlay.assert_called_once()


def test_set_video_stopped_defers_load(mocker):
    block = mocker.Mock()
    block.video_params = None
    block.is_video_initialized = False
    video = Video(uri="http://example.com/a.mp4", is_paused=True, is_stopped=True)

    VideoBlock.set_video(block, video)

    assert block.video_params is video
    block._present_stopped.assert_called_once()
    block._start_load.assert_not_called()
    block.reset.assert_not_called()


def test_apply_snapshot_stopped_destroys_driver(mocker):
    block = mocker.Mock()
    snapshot = Video(uri="http://example.com/a.mp4", is_paused=True, is_stopped=True)
    block.video_params = Video(uri=snapshot.uri, is_paused=False, is_stopped=False)
    block._default_title = "a.mp4"
    block._take_snapshot_params = partial(VideoBlock._take_snapshot_params, block)

    VideoBlock.apply_snapshot(block, snapshot)

    assert block.video_params.is_stopped is True
    block._destroy_video_driver.assert_called_once()
    block._present_stopped.assert_called_once()
    block._start_load.assert_not_called()


def test_apply_snapshot_playing_on_stopped_starts_load(mocker):
    block = mocker.Mock()
    snapshot = Video(uri="http://example.com/a.mp4", is_paused=False, is_stopped=False)
    block.video_params = Video(uri=snapshot.uri, is_paused=True, is_stopped=True)
    block.is_video_initialized = False
    block._default_title = "a.mp4"
    block._take_snapshot_params = partial(VideoBlock._take_snapshot_params, block)

    VideoBlock.apply_snapshot(block, snapshot)

    assert block.video_params.is_stopped is False
    block._start_load.assert_called_once()
    block._present_stopped.assert_not_called()
    block._destroy_video_driver.assert_not_called()


def test_set_video_playing_starts_load(mocker):
    block = mocker.Mock()
    block.video_params = None
    block.is_video_initialized = False
    video = Video(uri="http://example.com/a.mp4", is_paused=False, is_stopped=False)

    VideoBlock.set_video(block, video)

    block._present_stopped.assert_not_called()
    block._start_load.assert_called_once()


def test_set_pause_uninitialized_stopped_loads(mocker):
    block = mocker.Mock()
    block._is_state_change_in_progress = False
    block.is_video_initialized = False
    block.video_params = mocker.Mock()

    VideoBlock.set_pause(block, False)

    block._load_and_play.assert_called_once()
    block.video_driver.play.assert_not_called()
    block.video_driver.set_pause.assert_not_called()


def test_set_pause_uninitialized_pause_is_kept(mocker):
    block = mocker.Mock()
    block._is_state_change_in_progress = False
    block.is_video_initialized = False
    block.video_params = mocker.Mock(is_stopped=False)

    VideoBlock.set_pause(block, True)

    assert block._pending_pause is True
    block._set_playback_state.assert_called_once_with(VideoInitialState.PAUSED)
    block._load_and_play.assert_not_called()
    block.video_driver.set_pause.assert_not_called()


def test_switch_video_stopped_same_file_loads(mocker):
    uri = Path("/tmp/a.mp4")
    block = mocker.Mock()
    block.is_local_file = True
    block.video_params = mocker.Mock(uri=uri)
    block.is_video_initialized = False
    block.is_pause_wanted = False
    block.is_closing = False

    block.navigation = NavigationControl(block)

    block.navigation.switch_video(uri)

    block._load_and_play.assert_called_once()
    block.seek.assert_not_called()
    block.set_video.assert_not_called()


def test_switch_video_initialized_same_file_seeks(mocker):
    uri = Path("/tmp/a.mp4")
    block = mocker.Mock()
    block.is_local_file = True
    block.video_params = mocker.Mock(uri=uri)
    block.is_video_initialized = True
    block.is_pause_wanted = False
    block.is_closing = False
    block.loop_start = 0

    block.navigation = NavigationControl(block)

    block.navigation.switch_video(uri)

    block._seek_loop_start.assert_called_once_with()
    block._load_and_play.assert_not_called()


def test_switch_video_stopped_other_file_starts_playback(mocker):
    block = mocker.Mock()
    block.is_local_file = True
    block.video_params = mocker.Mock(uri=Path("/tmp/a.mp4"))
    block.is_video_initialized = False
    block.is_pause_wanted = False
    block.is_closing = False

    block.navigation = NavigationControl(block)

    block.navigation.switch_video(Path("/tmp/b.mp4"))

    assert block.video_params.uri == Path("/tmp/b.mp4")
    assert block.video_params.playback_state is VideoInitialState.PLAYING
    block.set_video.assert_called_once_with(block.video_params)


def test_loop_end_is_the_actual_end(mocker):
    """No margin cut off the end, VLC wraps the input around on its own."""
    block = _block(mocker, loop_end=None)
    block.video_driver.length = 400

    assert VideoBlock.loop_end.fget(block) == 400


def test_loop_end_without_driver(mocker):
    block = _block(mocker, loop_end=None)
    block.video_driver = None

    assert VideoBlock.loop_end.fget(block) == 0


def test_loop_end_explicit_wins(mocker):
    block = _block(mocker, loop_end=1500)
    block.video_driver.length = 2000

    assert VideoBlock.loop_end.fget(block) == 1500


def _wrap_block(mocker, last_time, is_settling=False, length=10000):
    block = mocker.Mock()
    block._last_time = last_time
    block._seek_settle_timer.isActive.return_value = is_settling
    block.video_driver.length = length

    return block


def test_first_time_update_is_not_a_wrap(mocker):
    block = _wrap_block(mocker, None)

    assert VideoBlock._is_loop_wrapped(block, 150) is False
    assert block._last_time == 150


def test_time_moving_forward_is_not_a_wrap(mocker):
    block = _wrap_block(mocker, 150)

    assert VideoBlock._is_loop_wrapped(block, 400) is False
    assert block._last_time == 400


def test_time_falling_back_to_the_start_is_a_wrap(mocker):
    block = _wrap_block(mocker, 9655)

    assert VideoBlock._is_loop_wrapped(block, 401) is True
    assert block._last_time == 401


def test_time_jitter_is_not_a_wrap(mocker):
    """A stream reports its time a few ms backwards now and then."""
    block = _wrap_block(mocker, 2318)

    assert VideoBlock._is_loop_wrapped(block, 2317) is False


def test_short_video_wrap(mocker):
    """A 400ms video hands back only what it has."""
    block = _wrap_block(mocker, 391, length=400)

    assert VideoBlock._is_loop_wrapped(block, 291) is True


def test_no_wrap_without_a_length(mocker):
    block = _wrap_block(mocker, 9655, length=0)

    assert VideoBlock._is_loop_wrapped(block, 401) is False


def test_settling_seek_is_not_a_wrap(mocker):
    """Time updates sent before a seek landed are not a finished pass."""
    block = _wrap_block(mocker, 100, is_settling=True)

    # a stale update from before the seek, then the player settling on it
    assert VideoBlock._is_loop_wrapped(block, 1950) is False
    assert VideoBlock._is_loop_wrapped(block, 150) is False

    assert block._last_time == 100


def test_wrapped_plain_loop_lets_vlc_be(mocker):
    block = _block(mocker, end_action=VideoEndAction.LOOP_FILE)

    VideoBlock._loop_wrapped(block)

    block.loop_end_action.assert_not_called()


def test_wrapped_random_start_acts(mocker):
    block = _block(mocker, end_action=VideoEndAction.LOOP_FILE, is_start_random=True)

    VideoBlock._loop_wrapped(block)

    block.loop_end_action.assert_called_once()


def test_wrapped_with_loop_start_acts(mocker):
    block = _block(mocker, end_action=VideoEndAction.LOOP_FILE, loop_start=1500)

    VideoBlock._loop_wrapped(block)

    block.loop_end_action.assert_called_once()


def test_wrapped_stop_acts(mocker):
    block = _block(mocker, end_action=VideoEndAction.STOP)

    VideoBlock._loop_wrapped(block)

    block.loop_end_action.assert_called_once()


def _playing_block(mocker, is_wrapped):
    block = mocker.Mock()
    block.is_video_initialized = True
    block.is_live = False
    block.is_stopped = False
    block.loop_start = 0
    block.loop_end = 2000
    block.video_driver.length = 60000
    block._is_loop_wrapped.return_value = is_wrapped
    # no seek on its way anywhere
    block._follow_seek.return_value = False

    return block


def test_time_changed_plays_up_to_the_end(mocker):
    """The last stretch of a video is not cut off any more."""
    block = _playing_block(mocker, is_wrapped=False)

    VideoBlock.time_changed(block, 1903)

    block._loop_wrapped.assert_not_called()
    block.seek.assert_not_called()
    block.loop_end_action.assert_not_called()


def test_time_changed_picks_up_the_wrap(mocker):
    block = _playing_block(mocker, is_wrapped=True)

    VideoBlock.time_changed(block, 100)

    block._loop_wrapped.assert_called_once()
    block.seek.assert_not_called()
    block.loop_end_action.assert_not_called()


def test_time_changed_sends_the_video_back_into_the_loop(mocker):
    block = _playing_block(mocker, is_wrapped=False)
    block.loop_start = 30000

    VideoBlock.time_changed(block, 12000)

    block._seek_loop_start.assert_called_once_with()


def test_time_changed_leaves_a_seek_on_its_way_alone(mocker):
    """A stream reports the segment it landed in before the time it was sent to.

    Seconds back from the aim, that is short of a loop's start, and on a
    short video as far back as a pass coming round would go.
    """
    block = _playing_block(mocker, is_wrapped=True)
    block.loop_start = 30000
    block._follow_seek.return_value = True

    VideoBlock.time_changed(block, 30000 - 2300)

    block._loop_wrapped.assert_not_called()
    block.seek.assert_not_called()
    block.loop_end_action.assert_not_called()


@pytest.mark.parametrize(
    ("time_ms", "seek_target", "arriving"),
    [
        (27700, None, 27700),
        # still landing, a hair short on a file or seconds short on a stream
        (29990, 30000, 30000),
        (27700, 30000, 30000),
        (30000, 30000, 30000),
        # further short than any landing: it went somewhere else
        (30000 - SEEK_LANDING_MS - 1, 30000, 30000 - SEEK_LANDING_MS - 1),
    ],
)
def test_arriving_time(time_ms, seek_target, arriving):
    assert arriving_time(time_ms, seek_target) == arriving


# aimed at 30000, first seen short of it at 27700, the way a stream lands
TARGET = 30000
LANDED = 27700


@pytest.mark.parametrize(
    ("time_ms", "landed_ms", "rate", "landing"),
    [
        # the aim repeated back before anything has happened
        (TARGET, None, 1, SeekLanding.LANDING),
        (LANDED, None, 1, SeekLanding.LANDING),
        (LANDED + 15, LANDED, 1, SeekLanding.LANDING),
        (TARGET + 400, LANDED, 1, SeekLanding.ARRIVED),
        # landed short for good, and playing on from there
        (LANDED + SEEK_LANDED_MOVE_MS + 1, LANDED, 1, SeekLanding.ARRIVED),
        # gone round from the end of a short video while landing
        (300, 20000, 1, SeekLanding.ASTRAY),
        (LANDED - SEEK_LANDED_MOVE_MS - 1, LANDED, 1, SeekLanding.ASTRAY),
        # where a seek before it went, which this one never took over from
        (TARGET - SEEK_LANDING_MS - 1, None, 1, SeekLanding.ASTRAY),
        (TARGET + SEEK_ARRIVAL_MS + 1, None, 1, SeekLanding.ASTRAY),
        # four times as fast covers four times the ground between reports
        (TARGET + SEEK_ARRIVAL_MS + 1, None, 4, SeekLanding.ARRIVED),
    ],
)
def test_seek_landing(time_ms, landed_ms, rate, landing):
    assert seek_landing(time_ms, TARGET, landed_ms, rate) is landing


def test_seek_holds_off_wrap_detection(mocker):
    block = mocker.Mock()
    block.is_video_initialized = True
    block.is_live = False
    block.loop_start = 0
    block.loop_end = 2000
    block.video_driver.length = 2000
    block.sponsorblock._skip_spans = ()

    VideoBlock.seek(block, 1500)

    block.video_driver.set_time.assert_called_once_with(1500)
    assert block._last_time == 1500
    block._seek_settle_timer.start.assert_called_once()


def test_seek_marks_itself_before_it_is_made(mocker):
    """The mark has to be down before libVLC is asked to move.

    The single process drivers call libVLC on this very thread, and it
    reports the new time from inside the call. A wheel seek past the end
    lands back at the start, and marked afterwards that update reads as a
    finished pass -- running the end action from inside the seek itself.
    """
    block = mocker.Mock()
    block.is_video_initialized = True
    block.is_live = False
    block.loop_start = 0
    block.loop_end = 10000
    block.video_driver.length = 10000
    block.sponsorblock._skip_spans = ()
    seen = {}

    def _set_time(seek_ms):
        seen["last_time"] = block._last_time
        seen["is_settling"] = block._seek_settle_timer.start.called

    block.video_driver.set_time.side_effect = _set_time

    VideoBlock.seek(block, 50)

    assert seen == {"last_time": 50, "is_settling": True}


def _shift_block(mocker, end_action, time=9950, length=10000, **video_kwargs):
    block = _block(mocker, end_action=end_action, **video_kwargs)
    block.is_video_initialized = True
    block.is_live = False
    block.time = time
    block.video_driver.length = length
    block.loop_start = VideoBlock.loop_start.fget(block)
    block.loop_end = VideoBlock.loop_end.fget(block)
    block.is_end_a_loop = VideoBlock.is_end_a_loop.fget(block)

    return block


def test_seek_past_the_end_runs_the_end_action(mocker):
    """A video meant to move on at the end moves on when seeked there."""
    block = _shift_block(mocker, VideoEndAction.NEXT_FILE)

    VideoBlock.seek_shift_ms(block, 100)

    block.loop_end_action.assert_called_once_with()
    block.seek.assert_not_called()


def test_seek_past_the_end_of_a_looping_video_carries_on(mocker):
    """Wheeling through a looping video stays continuous."""
    block = _shift_block(mocker, VideoEndAction.LOOP_FILE)

    VideoBlock.seek_shift_ms(block, 100)

    block.seek.assert_called_once_with(50)
    block.loop_end_action.assert_not_called()


def test_seek_past_the_end_of_a_segment_carries_on(mocker):
    """A segment loops whatever the end action says, so the seek wraps."""
    block = _shift_block(
        mocker, VideoEndAction.STOP, time=4950, loop_start=1000, loop_end=5000
    )

    VideoBlock.seek_shift_ms(block, 100)

    block.seek.assert_called_once_with(1050)
    block.loop_end_action.assert_not_called()


def test_seek_within_the_video_is_left_alone(mocker):
    block = _shift_block(mocker, VideoEndAction.STOP, time=5000)

    VideoBlock.seek_shift_ms(block, 100)

    block.seek.assert_called_once_with(5100)
    block.loop_end_action.assert_not_called()


def test_seek_before_the_start_still_wraps_to_the_end(mocker):
    """Only the end has an end action; the start keeps wrapping."""
    block = _shift_block(mocker, VideoEndAction.STOP, time=50)

    VideoBlock.seek_shift_ms(block, -100)

    block.seek.assert_called_once_with(9950)
    block.loop_end_action.assert_not_called()


@pytest.mark.parametrize("left_behind", [None, "loading"])
def test_manual_seek_past_the_end_that_takes_the_player_away(mocker, left_behind):
    """Stopped and closed leave no player, and the next file leaves a new one.

    Neither has a position left to report.
    """
    block = mocker.Mock()
    block.is_video_initialized = True
    block.is_live = False

    def _seek_shift_percent(shift_percent):
        block.video_driver = None if left_behind is None else mocker.Mock()
        block.is_video_initialized = False

    block.seek_shift_percent = _seek_shift_percent

    VideoBlock.manual_seek(block, "seek_shift_percent", 1)

    block.sync_time.emit.assert_not_called()
    block.sync_percent.emit.assert_not_called()


class _ZeroLengthFrame(VideoFrameDummy):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self._fake_media_track = dataclasses.replace(self._fake_media_track, length=0)


def _player_context():
    context = MagicMock()
    context.is_overlay_hide_on_timeout = False
    context.is_drag_ui = False
    context.is_disable_overlay = False
    context.is_show_overlay_border = False
    context.overlay_timeout = 1
    context.synced_view = None
    context.lists = MediaListsRegistry()

    return context


def test_zero_length_loop_file_does_not_seek_to_start(mocker, tmp_path):
    """A file VLC reports with no length is not past its end on every tick.

    loop_end falls back to that length. Loop File would then seek to 0 on
    each time update, VLC would refuse it, and the log would fill.
    """

    parent = QWidget()
    video_file = tmp_path / "clip.mp4"
    video_file.touch()

    block = VideoBlock(
        video_driver=_ZeroLengthFrame, context=_player_context(), parent=parent
    )

    try:
        block.set_video(
            Video(
                uri=video_file,
                playback_state=VideoInitialState.PAUSED,
                end_action=VideoEndAction.LOOP_FILE,
            )
        )

        assert block.is_video_initialized
        assert block.video_driver.length == 0
        assert block.video_params.loop_start is None
        assert block.video_params.loop_end is None

        set_time = mocker.spy(block.video_driver, "set_time")

        for step in range(20):
            block.video_driver.time_changed.emit((step + 1) * 100)

        assert set_time.call_count == 0
    finally:
        block.cleanup()
        block.url_resolver.cleanup()


# --- The end-of-track blip (docs/progress/end-of-track-blip.md) -------------
#
# A file whose end action takes it out of its cell (another file, a pause at
# the start, a stop, a close) must not be started over for a moment before
# that action runs. Since b14e633 every input was opened with
# :input-repeat, so VLC began another pass of the file at its end and the
# end action only ran once the time had fallen back: the first moments of
# the file played again while the next one loaded.

LEAVING_ACTIONS = (
    VideoEndAction.NEXT_FILE,
    VideoEndAction.PREVIOUS_FILE,
    VideoEndAction.SHUFFLE_FILE,
    VideoEndAction.PAUSE,
    VideoEndAction.STOP,
    VideoEndAction.CLOSE,
)


def _opened_options(end_action) -> list[str]:
    """The options VLC is given for a file with this end action."""

    from tests.test_vlc_player_loop import _FakeInstance, _FakeMedia, _MinimalPlayer

    media = _FakeMedia()
    player = _MinimalPlayer(vlc_instance=_FakeInstance(media))
    uri = "http://example.com/a.mp4"
    player.load_video(
        MediaInput(
            uri=uri,
            is_live=False,
            is_audio_only=False,
            size=(640, 360),
            video=Video(uri=uri, end_action=end_action),
        )
    )

    return media.options


@pytest.mark.parametrize("end_action", LEAVING_ACTIONS, ids=lambda a: a.name)
def test_a_leaving_file_is_not_started_over_by_vlc_at_its_end(end_action):
    """VLC is not told to begin another pass, and holds the last picture
    at the end instead of stopping on black."""

    options = _opened_options(end_action)

    assert not [opt for opt in options if opt.startswith(":input-repeat")]
    assert ":play-and-pause" in options


@pytest.mark.parametrize("end_action", LEAVING_ACTIONS, ids=lambda a: a.name)
def test_the_end_of_a_leaving_file_runs_its_end_action(mocker, end_action):
    """What VLC says once it holds at the end is what runs the end action:
    no time falling back to the start is waited for."""

    block = _block(mocker, end_action=end_action, loop_end=None)
    block.is_video_initialized = True

    VideoBlock._end_reached(block)

    block.loop_end_action.assert_called_once_with()


# --- Loop stays seamless (step 4) ------------------------------------------


def _opened(video: Video, is_audio_only=False):
    """The options VLC is given for this video, and the player that gave them."""

    from tests.test_vlc_player_loop import _FakeInstance, _FakeMedia, _MinimalPlayer

    media = _FakeMedia()
    player = _MinimalPlayer(vlc_instance=_FakeInstance(media))
    player.load_video(
        MediaInput(
            uri=str(video.uri),
            is_live=False,
            is_audio_only=is_audio_only,
            size=(0, 0) if is_audio_only else (640, 360),
            video=video,
        )
    )

    return media.options, player


def _repeats(options) -> bool:
    return any(opt.startswith(":input-repeat=") for opt in options)


@pytest.mark.parametrize(
    ("uri", "is_audio_only"),
    [
        ("/music/song.opus", True),
        ("/music/song.ogg", True),
        ("/clips/short-400ms.mp4", False),
        ("/movies/feature.mkv", False),
    ],
)
def test_loop_file_still_goes_round_in_place(uri, is_audio_only):
    """Loop This File is VLC's own wrap, with no hold at the end, for
    Ogg/Opus and a clip shorter than any margin as for anything else."""

    options, player = _opened(
        Video(uri=uri, end_action=VideoEndAction.LOOP_FILE), is_audio_only
    )

    assert _repeats(options)
    assert ":play-and-pause" not in options
    assert player._is_end_held is False


@pytest.mark.parametrize("end_action", LEAVING_ACTIONS, ids=lambda a: a.name)
@pytest.mark.parametrize(
    "marks", [(1000, 5000), (1000, None), (None, 5000)], ids=["a-b", "a", "b"]
)
def test_a_segment_still_goes_round_whatever_the_end_action(end_action, marks):
    """A-B and segment loops are loops: the wrap takes the video back to
    the loop's start, as before."""

    loop_start, loop_end = marks
    options, player = _opened(
        Video(
            uri="/movies/a.mp4",
            end_action=end_action,
            loop_start=loop_start,
            loop_end=loop_end,
        )
    )

    assert _repeats(options)
    assert ":play-and-pause" not in options
    assert player._is_end_held is False


def test_a_pause_on_a_looping_file_is_a_pause(mocker):
    """Only a held input's unasked pause is its end; any other is shown."""

    _, player = _opened(Video(uri="/movies/a.mp4", end_action=VideoEndAction.LOOP_FILE))
    player.is_video_initialized = True
    player.notify_end_reached = mocker.Mock()
    player.notify_playback_status_changed = mocker.Mock()

    player.cb_paused(None)

    player.notify_end_reached.assert_not_called()
    player.notify_playback_status_changed.assert_called_once_with(True)


def test_an_end_on_a_looping_file_is_a_new_pass(mocker):
    """The media list player's repeat backstop starts it over as before."""

    _, player = _opened(Video(uri="/movies/a.mp4", end_action=VideoEndAction.LOOP_FILE))
    player.is_video_initialized = True
    player._arm_tracks_reapply = mocker.Mock()
    player.notify_end_reached = mocker.Mock()

    player.cb_end_reached(None)

    player.notify_end_reached.assert_not_called()
    player._arm_tracks_reapply.assert_called_once()


# --- The end action changing while the file plays (step 5) -----------------
#
# The player opens a file by its end action then: held at the end for one
# that leaves, going round for a loop. Shift+L, the menu or the Sync panel
# can change it while the file plays, and the cell tells the player.


class _FakeVlcPlayer:
    def __init__(self, state=None):
        self.calls = []
        self.state = state

    def set_pause(self, is_paused):
        self.calls.append(("set_pause", is_paused))

    def set_time(self, ms):
        self.calls.append(("set_time", ms))

    def play(self):
        self.calls.append(("play",))

    def get_state(self):
        return self.state


def _playing(mocker, end_action, length=10000):
    """A player that opened a file with this end action and plays it."""

    from types import SimpleNamespace

    _, player = _opened(Video(uri="/movies/a.mp4", end_action=end_action))
    player.is_video_initialized = True
    player.media = SimpleNamespace(length=length, is_audio_only=True)
    player._media_player = _FakeVlcPlayer()
    player._playlist_player = mocker.Mock()
    player._note_stall_progress = mocker.Mock()
    player._reapply_tracks_after_restart = mocker.Mock()
    player._arm_tracks_reapply_if_renumbered = mocker.Mock()
    player._start_end_timer = mocker.Mock()
    player.notify_end_reached = mocker.Mock()
    player.notify_playback_status_changed = mocker.Mock()
    return player


from gridplayer.vlc_player.player_base import END_LEAVE_LEAD_MS  # noqa: E402


def _time(player, ms):
    from types import SimpleNamespace

    player.cb_time_changed(SimpleNamespace(u=SimpleNamespace(new_time=ms)))


def test_loop_turned_off_mid_file_leaves_it_before_it_comes_round(mocker):
    """Opened under Loop This File, so VLC would wrap it; turned to Next
    while it plays, it is paused just ahead of its end and the end action
    runs, so the start is never played again."""

    player = _playing(mocker, VideoEndAction.LOOP_FILE)

    player.set_end_is_loop(False)
    _time(player, 8000)

    (delay_s,), _ = player._start_end_timer.call_args
    assert delay_s == pytest.approx((10000 - 8000 - END_LEAVE_LEAD_MS) / 1000)

    player._leave_before_wrap()

    assert player._media_player.calls == [("set_pause", True)]
    player.notify_end_reached.assert_called_once_with()

    # VLC saying it paused is not a pause for the cell to show
    player.cb_paused(None)
    player.notify_playback_status_changed.assert_not_called()
    player.notify_end_reached.assert_called_once_with()


def test_the_watch_keeps_to_the_playback_rate(mocker):
    player = _playing(mocker, VideoEndAction.LOOP_FILE)
    player._media_player.set_rate = mocker.Mock()
    player.set_playback_rate(2.0)

    player.set_end_is_loop(False)
    _time(player, 8000)

    (delay_s,), _ = player._start_end_timer.call_args
    assert delay_s == pytest.approx((10000 - 8000 - END_LEAVE_LEAD_MS) / 1000 / 2)


def test_a_loop_not_turned_off_is_not_watched(mocker):
    player = _playing(mocker, VideoEndAction.LOOP_FILE)

    _time(player, 8000)

    player._start_end_timer.assert_not_called()


def test_loop_turned_back_on_before_the_end_goes_round_after_all(mocker):
    player = _playing(mocker, VideoEndAction.LOOP_FILE)
    player.set_end_is_loop(False)
    _time(player, 8000)
    timer = mocker.Mock()
    player._end_timer = timer

    player.set_end_is_loop(True)
    player._leave_before_wrap()

    timer.cancel.assert_called_once_with()
    assert player._media_player.calls == []
    player.notify_end_reached.assert_not_called()


def test_loop_turned_on_mid_file_starts_it_over_from_its_hold(mocker):
    """Opened under Next, so VLC holds it at its end; Loop This File by
    then, it goes round instead of holding there."""

    player = _playing(mocker, VideoEndAction.NEXT_FILE)

    player.set_end_is_loop(True)
    player.cb_paused(None)

    assert player._media_player.calls == [("set_time", 0), ("play",)]
    player.notify_end_reached.assert_not_called()
    player.notify_playback_status_changed.assert_not_called()


def test_loop_turned_on_while_held_starts_it_over(mocker):
    player = _playing(mocker, VideoEndAction.NEXT_FILE)
    player.cb_paused(None)
    player.notify_end_reached.assert_called_once_with()

    player.set_end_is_loop(True)

    assert player._media_player.calls == [("set_time", 0), ("play",)]


def test_an_input_vlc_ended_is_started_over_from_the_list(mocker):
    from gridplayer.vlc_player.libvlc import vlc

    player = _playing(mocker, VideoEndAction.NEXT_FILE)
    player._media_player.state = vlc.State.Ended
    player.cb_end_reached(None)

    player.set_end_is_loop(True)

    player._playlist_player.play_item_at_index.assert_called_once_with(0)


def test_a_pause_asked_while_held_is_confirmed(mocker):
    """Pause at Start or a bookmark hold pauses a cell VLC already holds:
    the cell hears it paused, with nothing asked of VLC."""

    player = _playing(mocker, VideoEndAction.NEXT_FILE)
    player.cb_paused(None)

    player.set_pause(True)

    player.notify_playback_status_changed.assert_called_once_with(True)
    assert player._media_player.calls == []
    assert player._is_paused is True


def test_playing_on_from_a_hold_is_a_new_end_to_come(mocker):
    player = _playing(mocker, VideoEndAction.NEXT_FILE)
    player.cb_paused(None)
    player.set_pause(False)
    player._is_pause_asked = False

    player.cb_paused(None)

    assert player.notify_end_reached.call_count == 2


class _Cell:
    """The parts of a VideoBlock that keep the player told of its end."""

    is_end_a_loop = property(VideoBlock.is_end_a_loop.fget)
    set_end_action = VideoBlock.set_end_action
    toggle_loop_file = VideoBlock.toggle_loop_file
    _sync_end_mode = VideoBlock._sync_end_mode

    def __init__(self, mocker, video):
        self.video_params = video
        self.video_driver = mocker.Mock()
        self.navigation = mocker.Mock()
        self.info_change = mocker.Mock()
        self.is_live = False
        self._told_end_is_loop = None


def test_the_cell_tells_the_player_when_the_end_action_changes(mocker):
    """Once per change, at the change: the file may be held at its end."""

    cell = _Cell(
        mocker, Video(uri="/movies/a.mp4", end_action=VideoEndAction.LOOP_FILE)
    )

    cell._sync_end_mode()
    cell._sync_end_mode()
    cell.set_end_action(VideoEndAction.NEXT_FILE)
    cell.set_end_action(VideoEndAction.SHUFFLE_FILE)
    cell.toggle_loop_file()

    assert cell.video_driver.set_end_is_loop.call_args_list == [
        mocker.call(True),
        mocker.call(False),
        mocker.call(True),
    ]


def test_marks_set_mid_file_make_it_a_loop_for_the_player(mocker):
    cell = _Cell(
        mocker, Video(uri="/movies/a.mp4", end_action=VideoEndAction.NEXT_FILE)
    )
    cell._sync_end_mode()

    cell.video_params.loop_end = 5000
    cell._sync_end_mode()

    assert cell.video_driver.set_end_is_loop.call_args_list == [
        mocker.call(False),
        mocker.call(True),
    ]


def test_an_end_on_a_file_now_looping_is_not_left(mocker):
    """The player starts it over on hearing it is a loop now."""

    block = _block(mocker, end_action=VideoEndAction.LOOP_FILE, loop_end=None)
    block.is_video_initialized = True

    VideoBlock._end_reached(block)

    block.loop_end_action.assert_not_called()
