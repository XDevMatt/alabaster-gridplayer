"""Paused cells stay paused across loading, the next file, and a playlist."""

from unittest.mock import MagicMock

import pytest
from PyQt5.QtCore import QSettings
from PyQt5.QtWidgets import QApplication, QWidget

from gridplayer.models.playlist import Playlist
from gridplayer.models.video import Video
from gridplayer.params.static import VideoEndAction, VideoInitialState
from gridplayer.player.manager import Context
from gridplayer.player.managers.bookmarks import BookmarksRegistry
from gridplayer.player.managers.lists import MediaListsRegistry
from gridplayer.player.managers.video_blocks import VideoBlocksManager
from gridplayer.playlist_settings import PlaylistSettings
from gridplayer.settings import Settings
from gridplayer.widgets.video_block import VideoBlock
from gridplayer.widgets.video_frame_dummy import VideoFrameDummy


class _HeldFrame(VideoFrameDummy):
    """A stand-in that stays loading until the test lets the picture land.

    The pause asked for while it loads is the one that used to be dropped:
    the media input still said playing, so VLC came up playing unless the
    kept pause was sent once the video was ready.
    """

    def load_video(self, media_input):
        self._held_input = media_input
        self._paused_when_asked = media_input.video.is_paused
        self._pause_sent = None

    def set_pause(self, is_paused):
        self._pause_sent = is_paused
        super().set_pause(is_paused)

    def finish_load(self):
        self.load_video_finish(self._fake_media_track)
        self.time_changed.emit(0)
        # The kept pause is sent as the picture lands. A later "playing"
        # from the load itself would undo it, so only report the load's
        # own state when no pause was sent.
        if self._pause_sent is True:
            return
        self.playback_status_changed.emit(self._paused_when_asked)
        if not self._paused_when_asked:
            self.play()


@pytest.fixture(scope="module", autouse=True)
def _qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _isolated_settings(tmp_path):
    settings = Settings()
    real_settings = settings.settings
    settings.settings = QSettings(str(tmp_path / "test.ini"), QSettings.IniFormat)
    settings.set("video_defaults/dir_recursive", False)
    PlaylistSettings().clear()

    yield

    PlaylistSettings().clear()
    settings.settings = real_settings


def _context():
    context = MagicMock()
    context.is_overlay_hide_on_timeout = False
    context.is_drag_ui = False
    context.is_disable_overlay = False
    context.is_show_overlay_border = False
    context.overlay_timeout = 1
    context.synced_view = None
    context.lists = MediaListsRegistry()
    context.bookmarks = BookmarksRegistry()
    context.video_blocks = []
    return context


def _touch(root, *names):
    files = []
    for name in names:
        path = root / name
        path.touch()
        files.append(path)
    return files


def _overlay_shows_paused(block):
    return block.overlay.play_pause_button.is_off is False


@pytest.fixture
def make_cell():
    made = []

    def _make(uri, *, driver=_HeldFrame, paused=False):
        parent = QWidget()
        block = VideoBlock(video_driver=driver, context=_context(), parent=parent)
        block.set_video(
            Video(
                uri=uri,
                playback_state=(
                    VideoInitialState.PAUSED if paused else VideoInitialState.PLAYING
                ),
                end_action=VideoEndAction.NEXT_FILE,
            )
        )
        made.append((block, parent))
        return block

    yield _make

    for block, _parent in made:
        if block.video_driver is not None:
            block.video_driver._fake_player_timer.stop()
        block.cleanup()
        block.url_resolver.cleanup()


def test_pause_while_loading_is_shown_and_kept_when_the_picture_lands(
    make_cell, tmp_path
):
    video = tmp_path / "a.mp4"
    video.touch()
    block = make_cell(video)

    assert block.is_loading
    assert not block.is_video_initialized

    block.set_pause(True)

    assert block.video_params.is_paused
    assert block.is_pause_wanted
    assert _overlay_shows_paused(block)

    block.video_driver.finish_load()

    assert block.is_video_initialized
    assert block.video_params.is_paused
    assert block.is_pause_wanted
    assert _overlay_shows_paused(block)
    assert not block.video_driver._fake_player_timer.isActive()


def test_the_next_file_stays_paused_on_the_cell_and_the_overlay(make_cell, tmp_path):
    first, second = _touch(tmp_path, "a.mp4", "b.mp4")
    block = make_cell(first, driver=VideoFrameDummy, paused=True)

    assert block.video_params.uri == first
    assert block.video_params.is_paused
    assert _overlay_shows_paused(block)

    block.navigation.next()

    assert block.video_params.uri == second
    assert block.video_params.is_paused
    assert block.is_pause_wanted
    assert _overlay_shows_paused(block)
    assert not block.video_driver._fake_player_timer.isActive()


def test_a_playlist_saved_paused_opens_the_cell_paused(make_cell, tmp_path):
    video = tmp_path / "clip.mp4"
    video.touch()
    text = Playlist(
        videos=[Video(uri=video, playback_state=VideoInitialState.PAUSED)],
        save_state=True,
    ).dumps()

    parsed = Playlist.parse(text)
    assert parsed.videos[0].playback_state is VideoInitialState.PAUSED

    block = make_cell(parsed.videos[0].uri, driver=VideoFrameDummy, paused=False)
    block.set_video(parsed.videos[0])

    assert block.video_params.is_paused
    assert _overlay_shows_paused(block)
    assert not block.video_driver._fake_player_timer.isActive()


def test_pause_all_and_play_all_reach_every_cell(tmp_path):
    parent = QWidget()
    context = Context()
    context.video_driver = lambda: VideoFrameDummy
    context.bookmarks = BookmarksRegistry()
    context.lists = MediaListsRegistry()
    context.commands = MagicMock()
    manager = VideoBlocksManager(context=context, parent=parent)
    files = _touch(tmp_path, "one.mp4", "two.mp4")
    blocks = []

    try:
        for path in files:
            (block,) = manager.add_videos(
                [Video(uri=path, playback_state=VideoInitialState.PLAYING)]
            )
            blocks.append(block)
            assert not block.video_params.is_paused
            assert not _overlay_shows_paused(block)

        manager.cmd_all_pause()

        for block in blocks:
            assert block.video_params.is_paused
            assert _overlay_shows_paused(block)
            assert not block.video_driver._fake_player_timer.isActive()

        manager.cmd_all_play()

        for block in blocks:
            assert not block.video_params.is_paused
            assert not _overlay_shows_paused(block)
            assert block.video_driver._fake_player_timer.isActive()
    finally:
        for block in blocks:
            block.video_driver._fake_player_timer.stop()
            block.cleanup()
            block.url_resolver.cleanup()
        parent.deleteLater()
