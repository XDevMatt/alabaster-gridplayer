"""A playlist that names files that are gone: one summary, found files kept."""

import json
from pathlib import Path

from PyQt5.QtWidgets import QApplication, QPushButton

from gridplayer.dialogs.missing_files import MissingFilesDialog
from gridplayer.models.grid_state import GridState
from gridplayer.models.playlist import Playlist, Snapshot
from gridplayer.models.video import Video
from gridplayer.utils.missing_files import missing_media_paths
from tests.test_managers_playlist import _make_manager


def _touch(folder: Path, name: str) -> Path:
    path = folder / name
    path.write_bytes(b"0")
    return path


def _playlist_file(folder: Path, videos: list[Path], name: str = "show.gpls") -> Path:
    path = folder / name
    path.write_text(
        json.dumps(
            {
                "format": "gridplayer-playlist",
                "version": 1,
                "videos": [{"uri": str(video)} for video in videos],
            }
        ),
        encoding="utf-8",
    )
    return path


class TestParseKeepsMissingFiles:
    def test_json_keeps_the_missing_and_the_found(self, tmp_path):
        found = _touch(tmp_path, "found.mp4")
        gone = tmp_path / "gone.mp4"
        playlist = Playlist.read(_playlist_file(tmp_path, [found, gone]))

        assert [video.uri for video in playlist.videos] == [found, gone]
        assert missing_media_paths(playlist) == [gone]

    def test_legacy_keeps_the_missing_and_the_found(self, tmp_path):
        found = _touch(tmp_path, "found.mp4")
        gone = tmp_path / "gone.mp4"
        path = tmp_path / "old.gpl"
        path.write_text(f"#GRIDPLAYER\n{found}\n{gone}\n", encoding="utf-8")

        playlist = Playlist.read(path)

        assert [video.uri for video in playlist.videos] == [found, gone]
        assert missing_media_paths(playlist) == [gone]

    def test_paths_stay_absolute(self, tmp_path):
        found = _touch(tmp_path, "found.mp4")
        gone = tmp_path / "gone.mp4"
        playlist = Playlist.read(_playlist_file(tmp_path, [found, gone]))

        assert all(video.uri.is_absolute() for video in playlist.videos)
        dumped = json.loads(playlist.dumps())
        assert dumped["videos"][1]["uri"] == str(gone)

    def test_snapshots_count_too(self, tmp_path):
        found = _touch(tmp_path, "found.mp4")
        gone = tmp_path / "gone.mp4"
        playlist = Playlist(
            videos=[Video(uri=found)],
            snapshots={0: Snapshot(grid_state=GridState(), videos=[Video(uri=found)])},
        )
        playlist.snapshots[0].videos[0].uri = gone

        assert missing_media_paths(playlist) == [gone]


class TestOneSummary:
    def test_opening_emits_one_list_and_keeps_the_found(self, tmp_path, mocker):
        found = _touch(tmp_path, "found.mp4")
        gone_a = tmp_path / "gone-a.mp4"
        gone_b = tmp_path / "gone-b.mp4"
        path = _playlist_file(tmp_path, [found, gone_a, gone_b])

        manager, _parent = _make_manager()
        mocker.patch.object(manager, "load_playlist", return_value=True)
        mocker.patch.object(manager, "_set_saved_playlist")
        missing = []
        loaded = []
        manager.missing_files.connect(missing.append)
        manager.playlist_file_loaded.connect(loaded.append)

        manager.load_playlist_file(path)

        assert loaded == [path]
        assert missing == [[gone_a, gone_b]]

    def test_nothing_missing_says_nothing(self, tmp_path, mocker):
        found = _touch(tmp_path, "found.mp4")
        path = _playlist_file(tmp_path, [found])

        manager, _parent = _make_manager()
        mocker.patch.object(manager, "load_playlist", return_value=True)
        mocker.patch.object(manager, "_set_saved_playlist")
        missing = []
        manager.missing_files.connect(missing.append)

        manager.load_playlist_file(path)

        assert missing == []


class TestDialog:
    def test_count_list_and_copy(self, tmp_path):
        QApplication.instance() or QApplication([])
        paths = [tmp_path / "a.mp4", tmp_path / "b.mp4", tmp_path / "c.mp4"]
        dialog = MissingFilesDialog(paths)

        assert dialog.listed_text() == "\n".join(str(path) for path in paths)
        heading = dialog.layout().itemAt(0).widget().text()
        assert heading == "3 files were not found"

        copy = next(b for b in dialog.findChildren(QPushButton) if b.text() == "Copy")
        copy.click()
        assert QApplication.clipboard().text() == dialog.listed_text()

        dialog.deleteLater()

    def test_one_file_is_singular(self, tmp_path):
        QApplication.instance() or QApplication([])
        dialog = MissingFilesDialog([tmp_path / "gone.mp4"])

        heading = dialog.layout().itemAt(0).widget().text()
        assert heading == "1 file was not found"

        dialog.deleteLater()
