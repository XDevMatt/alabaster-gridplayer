"""A cell keeps the settings applied to it when it goes on to another file.

New cells still start from the New Videos defaults. A saved playlist still
restores each cell's own values, including after that cell advances.
"""

from pathlib import Path
from unittest.mock import Mock

import pytest
from PyQt5.QtWidgets import QApplication

from gridplayer.models.audio_selection import AudioLanguage, AudioTrackId
from gridplayer.models.cell_profile import CellProfile
from gridplayer.models.playlist import Playlist
from gridplayer.models.video import Video
from gridplayer.params.static import (
    AspectFilter,
    VideoCellViewMode,
    VideoCrop,
    VideoEndAction,
    VideoInitialState,
    VideoTransform,
)
from gridplayer.playlist_settings import PlaylistSettings
from gridplayer.widgets.video_block_navigation import NavigationControl


@pytest.fixture(scope="module", autouse=True)
def _qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _clean_overrides():
    PlaylistSettings().clear()
    yield
    PlaylistSettings().clear()


def _files(tmp_path: Path, *names: str) -> list[Path]:
    paths = []
    for name in names:
        path = tmp_path / name
        path.write_bytes(b"")
        paths.append(path)
    return paths


def _cell(video: Video) -> Mock:
    block = Mock()
    block.is_local_file = True
    block.video_params = video
    block.is_video_initialized = True
    block.is_pause_wanted = False
    block.is_closing = False
    block.navigation = NavigationControl(block)
    return block


def _tuned(uri: Path) -> Video:
    return Video(
        uri=uri,
        cell_view_mode=VideoCellViewMode.FIT,
        aspect_ratio="4:3",
        scale=1.4,
        crop=VideoCrop(10, 0, 10, 0),
        transform=VideoTransform.ROTATE_90,
        rate=1.5,
        is_muted=False,
        volume=0.4,
        end_action=VideoEndAction.NEXT_FILE,
        aspect_filter=AspectFilter.REJECT,
        audio_selection=AudioLanguage(tag="es"),
        current_position=12_000,
        loop_start=1_000,
        loop_end=5_000,
        playback_state=VideoInitialState.PLAYING,
    )


CARRIED = (
    "cell_view_mode",
    "aspect_ratio",
    "scale",
    "crop",
    "transform",
    "rate",
    "is_muted",
    "volume",
    "end_action",
    "aspect_filter",
    "audio_selection",
)


def test_next_file_keeps_the_cell_settings(tmp_path):
    first, second = _files(tmp_path, "a.mp4", "b.mp4")
    video = _tuned(first)
    cell_id = video.id
    block = _cell(video)

    block.navigation.switch_to(second)

    kept = block.video_params
    assert kept is video
    assert kept.id == cell_id
    assert kept.uri == second
    for name in CARRIED:
        assert getattr(kept, name) == getattr(_tuned(first), name)
    block.set_video.assert_called_once_with(video)


def test_previous_file_keeps_the_cell_settings(tmp_path):
    first, second = _files(tmp_path, "a.mp4", "b.mp4")
    video = _tuned(second)
    block = _cell(video)

    block.navigation.switch_to(first)

    assert block.video_params.uri == first
    assert block.video_params.cell_view_mode is VideoCellViewMode.FIT
    assert block.video_params.rate == 1.5
    assert block.video_params.transform is VideoTransform.ROTATE_90


def test_next_file_resets_only_what_belongs_to_the_file(tmp_path):
    first, second = _files(tmp_path, "a.mp4", "b.mp4")
    video = _tuned(first)
    block = _cell(video)

    block.navigation.switch_to(second)

    assert block.video_params.current_position == 0
    block.loop.reset.assert_called_once_with()
    block.audio.drop_external.assert_called_once_with()
    block.subtitles.drop_external.assert_called_once_with()


def test_a_new_cell_still_starts_from_the_defaults(tmp_path):
    first, second = _files(tmp_path, "a.mp4", "b.mp4")
    PlaylistSettings().set("video_defaults/cell_view_mode", VideoCellViewMode.FILL)
    PlaylistSettings().set("video_defaults/rate", 1.0)

    playing = _tuned(first)
    assert playing.cell_view_mode is VideoCellViewMode.FIT

    fresh = Video(uri=second)
    assert fresh.cell_view_mode is VideoCellViewMode.FILL
    assert fresh.rate == 1.0
    assert fresh.id != playing.id


def test_playlist_keeps_cell_settings_and_profiles(tmp_path):
    first, second = _files(tmp_path, "a.mp4", "b.mp4")
    video = _tuned(first)
    profile = CellProfile(aspect_filter=AspectFilter.ASK)
    text = Playlist(
        videos=[video],
        cell_profiles={video.id: profile},
    ).dumps()

    loaded = Playlist.parse(text)
    restored = loaded.videos[0]

    assert restored.id == video.id
    assert restored.cell_view_mode is VideoCellViewMode.FIT
    assert restored.aspect_ratio == "4:3"
    assert restored.rate == 1.5
    assert restored.scale == 1.4
    assert restored.transform is VideoTransform.ROTATE_90
    assert restored.end_action is VideoEndAction.NEXT_FILE
    assert loaded.cell_profiles[video.id] == profile

    block = _cell(restored)
    block.navigation.switch_to(second)

    assert block.video_params.id == video.id
    assert block.video_params.cell_view_mode is VideoCellViewMode.FIT
    assert block.video_params.rate == 1.5
    assert block.video_params.uri == second


def test_a_file_put_in_the_cell_keeps_the_cell_settings(tmp_path):
    first, second = _files(tmp_path, "a.mp4", "b.mp4")
    cell = _tuned(first)
    incoming = Video(uri=second)

    kept = incoming.with_cell_settings(cell)

    assert kept.id == cell.id
    assert kept.uri == second
    assert kept.cell_view_mode is VideoCellViewMode.FIT
    assert kept.aspect_ratio == "4:3"
    assert kept.scale == 1.4
    assert kept.rate == 1.5
    assert kept.transform is VideoTransform.ROTATE_90
    assert kept.is_muted is False
    assert kept.audio_selection == AudioLanguage(tag="es")
    assert kept.current_position == 0
    assert kept.loop_start is None
    assert incoming.cell_view_mode is VideoCellViewMode.FILL


def test_a_track_picked_for_the_old_file_is_not_kept(tmp_path):
    first, second = _files(tmp_path, "a.mp4", "b.mp4")
    cell = _tuned(first)
    cell.audio_selection = AudioTrackId(id=3)
    incoming = Video(uri=second)

    kept = incoming.with_cell_settings(cell)

    assert kept.audio_selection == incoming.audio_selection
    assert kept.cell_view_mode is VideoCellViewMode.FIT


def test_a_list_put_in_the_cell_still_goes_along_the_list(tmp_path):
    first, second = _files(tmp_path, "a.mp4", "b.mp4")
    cell = _tuned(first)
    cell.end_action = VideoEndAction.LOOP_FILE
    incoming = Video(
        uri=second,
        list_id=cell.id,
        list_index=0,
        end_action=VideoEndAction.NEXT_FILE,
    )

    kept = incoming.with_cell_settings(cell)

    assert kept.list_id == cell.id
    assert kept.end_action is VideoEndAction.NEXT_FILE
    assert kept.cell_view_mode is VideoCellViewMode.FIT
    assert kept.id == cell.id
