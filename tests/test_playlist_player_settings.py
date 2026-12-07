"""Player-settings mode, quit that does not wait, and volume that is not a change."""

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from PyQt5.QtWidgets import QApplication, QMessageBox, QWidget

from gridplayer.dialogs.messagebox import (
    TIMED_OUT,
    QCustomMessageBox,
    _close_when_unanswered,
)
from gridplayer.models.grid_state import GridCell, GridState
from gridplayer.models.playlist import Playlist, PlaylistVideoDefaults
from gridplayer.params.static import (
    QUIT_SAVE_TIMEOUT_MS,
    GridMode,
    SeekSyncMode,
    SettingsSource,
    UnsavedChangesMode,
)
from gridplayer.playlist_settings import PlaylistSettings, settings_come_from_player
from gridplayer.settings import Settings, _default_settings
from gridplayer.utils.unsaved_playlist import unsaved_copy_path
from tests.test_managers_playlist import (
    _ctx_with_grid,
    _make_manager,
    _video,
)


@pytest.fixture(autouse=True)
def _settings_get(mocker):
    """Answer with the shipped defaults, never with this machine's settings."""

    mocker.patch.object(Settings(), "get", side_effect=_default_settings.__getitem__)


def _player_settings(mocker):
    def get(key):
        if key == "playlist/settings_source":
            return SettingsSource.PLAYER
        return _default_settings[key]

    mocker.patch.object(Settings(), "get", side_effect=get)


def _with_video(video, grid, commands):
    ctx = _ctx_with_grid(grid, commands=commands)
    ctx.video_blocks = SimpleNamespace(
        blocks_for_ids=lambda _ids: [SimpleNamespace(video_params=video)]
    )
    return ctx


def test_the_file_is_where_settings_come_from_unless_the_player_says_so():
    assert _default_settings["playlist/settings_source"] is SettingsSource.FILE
    assert _default_settings["playlist/prompt_save_on_quit"] is False
    assert settings_come_from_player() is False
    assert QUIT_SAVE_TIMEOUT_MS == 5000


def test_opening_in_player_mode_does_not_write_or_apply_file_settings(tmp_path, mocker):
    _player_settings(mocker)
    video = _video("a")
    cell = GridCell(video_id="kept", row=0, col=0)
    playlist = Playlist(
        videos=[video],
        seek_sync_mode=SeekSyncMode.TIMECODE,
        seek_step_short=9.0,
        shuffle_on_load=True,
        video_defaults=PlaylistVideoDefaults(volume=0.25),
        grid_state=GridState(mode=GridMode.FIXED, rows=2, cols=2, cells=[cell]),
    )
    path = tmp_path / "show.gpls"
    playlist.save(path)
    before = path.read_bytes()
    assert b"timecode" in before
    assert b"video_defaults" in before

    commands = SimpleNamespace(shuffle_layout=mocker.Mock(), layout_order=list)
    manager, _parent = _make_manager(_with_video(video, GridState(), commands))
    grids = []
    manager.grid_state_loaded.connect(grids.append)

    manager.load_playlist_file(path)

    assert path.read_bytes() == before
    assert PlaylistSettings().is_overridden("playlist/seek_sync_mode") is False
    assert PlaylistSettings().get("playlist/seek_sync_mode") is SeekSyncMode.DISABLED
    assert PlaylistSettings().is_overridden("video_defaults/volume") is False
    commands.shuffle_layout.assert_not_called()
    assert grids[-1].mode is GridMode.AUTO_ROWS
    assert grids[-1].cells[0].video_id == "kept"


def test_the_next_save_in_player_mode_strips_embedded_settings(tmp_path, mocker):
    _player_settings(mocker)
    video = _video("a")
    playlist = Playlist(
        videos=[video],
        seek_sync_mode=SeekSyncMode.TIMECODE,
        seek_step_short=9.0,
        video_defaults=PlaylistVideoDefaults(volume=0.25),
        grid_state=GridState(
            mode=GridMode.FIXED,
            rows=2,
            cols=2,
            cells=[GridCell(video_id="kept", row=0, col=0)],
        ),
    )
    path = tmp_path / "show.gpls"
    playlist.save(path)

    grid = GridState(
        mode=GridMode.FIXED,
        rows=2,
        cols=2,
        cells=[GridCell(video_id="kept", row=0, col=0)],
    )
    commands = SimpleNamespace(layout_order=lambda: [video.id])
    manager, _parent = _make_manager(_with_video(video, grid, commands))
    manager.load_playlist_file(path)
    assert b"timecode" in path.read_bytes()

    assert manager.cmd_save_playlist() is True

    doc = json.loads(path.read_text(encoding="utf-8"))
    settings = doc.get("settings", {})
    assert "seek_sync_mode" not in settings
    assert "seek_step_short" not in settings
    assert "video_defaults" not in settings
    assert "mode" not in settings.get("grid_state", {})
    assert "rows" not in settings.get("grid_state", {})
    assert settings["grid_state"]["cells"][0]["video_id"] == "kept"
    assert doc["videos"][0]["uri"].endswith("/a.mp4")


def test_volume_and_mute_do_not_mark_the_playlist_changed():
    video = _video("a")
    commands = SimpleNamespace(layout_order=lambda: [video.id])
    manager, _parent = _make_manager(_with_video(video, GridState(), commands))
    manager._set_saved_playlist(Path("show.gpls"))

    assert manager._is_playlist_changed() is False

    video.volume = 0.4
    video.is_muted = False
    assert manager._is_playlist_changed() is False

    video.volume = 0.0
    video.is_muted = True
    assert manager._is_playlist_changed() is False

    video.rate = 2.0
    assert manager._is_playlist_changed() is True


def test_the_window_title_ends_with_a_star_while_dirty_and_clears_on_save():
    video = _video("a")
    commands = SimpleNamespace(layout_order=lambda: [video.id])
    manager, window = _make_manager(_with_video(video, GridState(), commands))
    manager._set_saved_playlist(Path("show.gpls"))

    assert window.windowTitle() == "show.gpls"

    video.volume = 0.4
    video.is_muted = False
    manager.update_window_title()
    assert window.windowTitle() == "show.gpls"

    video.rate = 2.0
    manager.update_window_title()
    assert window.windowTitle() == "show.gpls*"

    manager._set_saved_playlist(Path("show.gpls"))
    assert window.windowTitle() == "show.gpls"


def test_unsaved_copy_is_named_beside_the_original_and_does_not_replace_it(tmp_path):
    when = datetime(2026, 12, 7, 2, 56, tzinfo=timezone.utc)
    original = tmp_path / "show.gpls"
    original.write_text("original", encoding="utf-8")

    dest = unsaved_copy_path(original, when)

    assert dest.name == "show (unsaved 12-07 0256).gpls"
    assert dest.parent == original.parent
    assert dest.resolve() != original.resolve()

    dest.write_text("taken", encoding="utf-8")
    nxt = unsaved_copy_path(original, when)

    assert nxt.name == "show (unsaved 12-07 0256 2).gpls"
    assert dest.read_text(encoding="utf-8") == "taken"
    assert original.read_text(encoding="utf-8") == "original"


def test_unsaved_copy_of_a_file_that_already_has_that_name_is_a_different_file(
    tmp_path,
):
    when = datetime(2026, 12, 7, 14, 5, tzinfo=timezone.utc)
    original = tmp_path / "show (unsaved 12-07 1405).gpls"
    original.write_text("original", encoding="utf-8")

    dest = unsaved_copy_path(original, when)

    assert dest.resolve() != original.resolve()
    assert original.read_text(encoding="utf-8") == "original"


def test_quit_with_the_prompt_off_discards_without_writing(tmp_path, mocker):
    original = tmp_path / "show.gpls"
    original.write_text("ORIGINAL", encoding="utf-8")
    manager, _parent = _make_manager()
    manager._saved_playlist_path = original
    mocker.patch.object(manager, "_is_playlist_changed", return_value=True)
    asked = mocker.patch(
        "gridplayer.player.managers.playlist.QCustomMessageBox.timed_question"
    )
    wrote = mocker.patch.object(manager, "_write_playlist")
    copied = mocker.patch.object(manager, "_save_unsaved_copy")

    assert manager.check_playlist_quit() is True

    asked.assert_not_called()
    wrote.assert_not_called()
    copied.assert_not_called()
    assert original.read_text(encoding="utf-8") == "ORIGINAL"


def test_quit_question_waits_five_seconds(mocker):
    manager, _parent = _make_manager()
    manager._saved_playlist_path = Path("show.gpls")
    mocker.patch.object(manager, "_is_playlist_changed", return_value=True)
    PlaylistSettings().set("playlist/prompt_save_on_quit", True)
    asked = mocker.patch(
        "gridplayer.player.managers.playlist.QCustomMessageBox.timed_question",
        return_value=QMessageBox.Discard,
    )

    assert manager.check_playlist_quit() is True

    assert asked.call_args.kwargs["timeout_ms"] == QUIT_SAVE_TIMEOUT_MS


def test_an_unanswered_quit_saves_a_copy_and_leaves_the_original(tmp_path, mocker):
    original = tmp_path / "show.gpls"
    original.write_text("ORIGINAL", encoding="utf-8")
    taken = tmp_path / "show (unsaved 12-07 0256).gpls"
    taken.write_text("TAKEN", encoding="utf-8")

    mocker.patch(
        "gridplayer.player.managers.playlist._local_now",
        return_value=datetime(2026, 12, 7, 2, 56, tzinfo=timezone.utc),
    )
    mocker.patch(
        "gridplayer.player.managers.playlist.QCustomMessageBox.timed_question",
        return_value=TIMED_OUT,
    )
    PlaylistSettings().set("playlist/prompt_save_on_quit", True)

    manager, _parent = _make_manager()
    manager._saved_playlist_path = original
    mocker.patch.object(manager, "_is_playlist_changed", return_value=True)
    mocker.patch.object(manager, "_make_playlist", return_value=Playlist(videos=[]))

    assert manager.check_playlist_quit() is True

    assert original.read_text(encoding="utf-8") == "ORIGINAL"
    assert taken.read_text(encoding="utf-8") == "TAKEN"
    copy = tmp_path / "show (unsaved 12-07 0256 2).gpls"
    assert copy.is_file()
    assert (
        json.loads(copy.read_text(encoding="utf-8"))["format"] == "gridplayer-playlist"
    )
    assert manager._saved_playlist_path == original


def test_an_unanswered_quit_of_a_playlist_with_no_file_writes_nothing(mocker):
    PlaylistSettings().set("playlist/prompt_save_on_quit", True)
    mocker.patch(
        "gridplayer.player.managers.playlist.QCustomMessageBox.timed_question",
        return_value=TIMED_OUT,
    )
    manager, _parent = _make_manager()
    mocker.patch.object(manager, "_is_playlist_changed", return_value=True)
    save = mocker.patch.object(manager, "_make_playlist")

    assert manager._saved_playlist_path is None
    assert manager.check_playlist_quit() is True

    save.assert_not_called()


def test_cancel_on_quit_keeps_the_player_open_and_the_file(tmp_path, mocker):
    original = tmp_path / "show.gpls"
    original.write_text("ORIGINAL", encoding="utf-8")
    PlaylistSettings().set("playlist/prompt_save_on_quit", True)
    mocker.patch(
        "gridplayer.player.managers.playlist.QCustomMessageBox.timed_question",
        return_value=QMessageBox.Cancel,
    )
    manager, _parent = _make_manager()
    manager._saved_playlist_path = original
    mocker.patch.object(manager, "_is_playlist_changed", return_value=True)

    assert manager.check_playlist_quit() is False

    assert original.read_text(encoding="utf-8") == "ORIGINAL"
    assert list(tmp_path.iterdir()) == [original]


def test_an_unanswered_question_closes_itself():
    box = QCustomMessageBox(
        QMessageBox.Question,
        "Playlist",
        "Save changes?",
        QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
    )
    box._quit_timed_out = False
    timer = _close_when_unanswered(box, 0)

    QApplication.processEvents()

    assert box._quit_timed_out is True
    timer.stop()
    box.deleteLater()


def test_timed_question_reports_the_timeout():
    parent = QWidget()
    # The timer is 0 so the nested loop returns on the next pass, which is
    # the same close the 5 second question uses.
    answer = QCustomMessageBox.timed_question(
        parent,
        "Playlist",
        "Save changes?",
        buttons=QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
        info="Closing.",
        timeout_ms=0,
    )

    assert answer is TIMED_OUT
    parent.deleteLater()


def test_auto_save_on_quit_still_writes_the_original_when_the_prompt_is_off(
    tmp_path, mocker
):
    path = tmp_path / "show.gpls"
    path.write_text("OLD", encoding="utf-8")
    PlaylistSettings().set(
        "playlist/unsaved_changes", UnsavedChangesMode.AUTO_SAVE_DISCARD
    )
    asked = mocker.patch(
        "gridplayer.player.managers.playlist.QCustomMessageBox.timed_question"
    )
    video = _video("a")
    commands = SimpleNamespace(layout_order=lambda: [video.id])
    manager, _parent = _make_manager(_with_video(video, GridState(), commands))
    manager._saved_playlist_path = path
    mocker.patch.object(manager, "_is_playlist_changed", return_value=True)

    assert manager.check_playlist_quit() is True

    asked.assert_not_called()
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["videos"][0]["uri"].endswith("/a.mp4")
    assert not (tmp_path / "show (unsaved 12-07 0256).gpls").exists()
