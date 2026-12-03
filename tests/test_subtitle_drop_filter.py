"""Subtitle files dropped on a cell must not be filtered out first."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from PyQt5.QtCore import QMimeData, QUrl
from PyQt5.QtWidgets import QApplication, QWidget

from gridplayer.player.managers.add_videos import _video
from gridplayer.utils.external_subtitles import matching_dropped_subtitles
from gridplayer.utils.files import (
    extract_mime_uris,
    is_subtitle_file_name,
    split_media_and_subtitle_paths,
)


@pytest.fixture(scope="module", autouse=True)
def _qapp():
    return QApplication.instance() or QApplication([])


def _urls(*paths: Path) -> QMimeData:
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
    return mime


def _paths(uris: list[str]) -> list[Path]:
    return [Path(uri) for uri in uris]


def test_an_srt_is_a_subtitle_file():
    assert is_subtitle_file_name("movie.en.srt")
    assert is_subtitle_file_name("movie.VTT")
    assert not is_subtitle_file_name("movie.mp4")
    assert not is_subtitle_file_name("movie")


def test_a_drop_of_only_media_is_unchanged(tmp_path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"")

    assert _paths(extract_mime_uris(_urls(video))) == [video]
    assert _paths(extract_mime_uris(_urls(video), with_subtitles=True)) == [video]


def test_a_subtitle_file_is_kept_only_when_asked(tmp_path):
    subtitle = tmp_path / "clip.srt"
    subtitle.write_text("1\n00:00:00,000 --> 00:00:01,000\nHi\n")

    assert extract_mime_uris(_urls(subtitle)) == []
    assert _paths(extract_mime_uris(_urls(subtitle), with_subtitles=True)) == [subtitle]


def test_a_subtitle_beside_a_video_is_kept_when_asked(tmp_path):
    video = tmp_path / "clip.mp4"
    subtitle = tmp_path / "clip.srt"
    video.write_bytes(b"")
    subtitle.write_text("1\n")

    both = _urls(video, subtitle)
    assert _paths(extract_mime_uris(both)) == [video]
    assert _paths(extract_mime_uris(both, with_subtitles=True)) == [video, subtitle]



def test_a_file_url_is_still_recognized_as_a_subtitle(tmp_path):
    subtitle = tmp_path / "clip.srt"
    subtitle.write_text("1\n")

    uri = QUrl.fromLocalFile(str(subtitle)).toString()

    media, subtitles = split_media_and_subtitle_paths([uri])

    assert media == []
    assert subtitles == [subtitle.resolve()]


def test_a_mixed_drop_is_split_into_the_video_and_its_subtitle(tmp_path):
    video = tmp_path / "clip.mp4"
    subtitle = tmp_path / "clip.en.srt"
    video.write_bytes(b"")
    subtitle.write_text("1\n")

    media, subtitles = split_media_and_subtitle_paths([str(video), str(subtitle)])

    assert media == [str(video)]
    assert subtitles == [subtitle.resolve()]


def _video_cell(tmp_path):
    video = tmp_path / "feature.mkv"
    video.write_bytes(b"")
    attached = []
    cell = SimpleNamespace(
        is_empty_cell=False,
        video_params=SimpleNamespace(uri=video),
        subtitles=SimpleNamespace(add_external=attached.extend),
    )
    cell._attached = attached
    return cell


def _drop_manager(mocker):
    manager, parent = _make_drop_manager()
    added = []
    manager._ctx.commands.add_media = lambda *a, **k: added.append((a, k))
    mocker.patch(
        "gridplayer.player.managers.drag_n_drop.QCustomMessageBox.information",
        return_value=None,
    )
    manager._added = added
    manager._parent = parent
    return manager


def _make_drop_manager():
    from gridplayer.player.managers.drag_n_drop import DragNDropManager

    parent = QWidget()
    ctx = SimpleNamespace(
        is_drag_ui=False,
        grid_state=SimpleNamespace(mode=None),
        commands=SimpleNamespace(activate_window=lambda: None),
    )
    return DragNDropManager(context=ctx, parent=parent), parent


def test_an_srt_dropped_on_a_cell_is_attached_not_opened_as_a_video(tmp_path, mocker):
    cell = _video_cell(tmp_path)
    srt = tmp_path / "SDAB-177-en.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nHi\n")
    manager = _drop_manager(mocker)

    manager._finish_drop([str(srt)], None, None, cell, None, False)

    assert cell._attached == [srt.resolve()]
    assert manager._added == []


def test_an_srt_dropped_on_an_empty_cell_is_not_opened_as_a_video(tmp_path, mocker):
    srt = tmp_path / "SDAB-177-en.srt"
    srt.write_text("1\n")
    manager = _drop_manager(mocker)
    empty = SimpleNamespace(is_empty_cell=True)
    notice = mocker.patch(
        "gridplayer.player.managers.drag_n_drop.QCustomMessageBox.information",
        return_value=None,
    )

    manager._finish_drop([str(srt)], None, None, empty, None, False)

    assert manager._added == []
    assert notice.called


def test_an_srt_dropped_on_no_cell_is_not_opened_as_a_video(tmp_path, mocker):
    srt = tmp_path / "notes.srt"
    srt.write_text("1\n")
    manager = _drop_manager(mocker)
    notice = mocker.patch(
        "gridplayer.player.managers.drag_n_drop.QCustomMessageBox.information",
        return_value=None,
    )

    manager._finish_drop([str(srt)], None, None, None, None, False)

    assert manager._added == []
    assert notice.called


def test_a_video_dropped_with_its_subtitle_is_loaded_and_the_subtitle_goes_with_it(
    tmp_path, mocker
):
    video = tmp_path / "clip.mp4"
    srt = tmp_path / "clip.en.srt"
    video.write_bytes(b"")
    srt.write_text("1\n")
    manager = _drop_manager(mocker)

    manager._finish_drop([str(video), str(srt)], None, None, None, None, False)

    assert len(manager._added) == 1
    args, kwargs = manager._added[0]
    assert args[0] == [str(video)]
    assert kwargs["subtitles"] == [srt.resolve()]


def test_a_subtitle_file_is_not_a_video(tmp_path):
    srt = tmp_path / "clip.srt"
    srt.write_text("1\n")

    assert _video(srt) is None
    assert _video(str(srt)) is None


def test_matching_dropped_subtitles_follow_the_video_name(tmp_path):
    movie = tmp_path / "Movie.mp4"
    matching = [
        tmp_path / "Movie.srt",
        tmp_path / "Movie.en.srt",
    ]
    other = tmp_path / "Other.srt"
    for path in [*matching, other]:
        path.write_text("1\n")

    assert matching_dropped_subtitles(movie, [*matching, other]) == matching
