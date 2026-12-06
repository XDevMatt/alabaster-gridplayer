"""Sidecar discovery in the video folder and in configured search folders."""

from pathlib import Path

from gridplayer.utils.external_subtitles import (
    discover_subtitle_files,
    pick_auto_subtitle,
    prefer_sidecar,
)


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("1\n", encoding="utf-8")
    return path


def test_an_exact_sidecar_in_the_video_folder_is_preferred(tmp_path):
    video = _touch(tmp_path / "Movie.mkv")
    exact = _touch(tmp_path / "Movie.srt")
    english = _touch(tmp_path / "Movie.en.srt")
    downloads = tmp_path / "downloads"
    other = _touch(downloads / "Movie.fr.srt")

    assert pick_auto_subtitle(video, [downloads]) == exact
    assert prefer_sidecar(video, [english, exact]) == exact
    # does not leak the unused path into the assertion when unused
    assert other.is_file()


def test_english_is_preferred_when_there_is_no_exact_name(tmp_path):
    video = _touch(tmp_path / "Movie.mkv")
    english = _touch(tmp_path / "Movie.en.srt")
    french = _touch(tmp_path / "Movie.fr.srt")

    assert pick_auto_subtitle(video) == english
    assert prefer_sidecar(video, [french, english]) == english


def test_search_folders_are_checked_after_the_video_folder(tmp_path):
    videos = tmp_path / "videos"
    downloads = tmp_path / "downloads"
    video = _touch(videos / "Show.mkv")
    sidecar = _touch(downloads / "Show.en.srt")

    assert discover_subtitle_files(video, [downloads]) == [sidecar]
    assert pick_auto_subtitle(video, [downloads]) == sidecar
    assert pick_auto_subtitle(video, []) is None


def test_one_level_of_subfolder_is_searched_but_not_two(tmp_path):
    videos = tmp_path / "videos"
    downloads = tmp_path / "downloads"
    video = _touch(videos / "Show.mkv")
    one = _touch(downloads / "subs" / "Show.srt")
    two = _touch(downloads / "subs" / "deeper" / "Show.en.srt")

    found = discover_subtitle_files(video, [downloads])
    assert one in found
    assert two not in found


def test_a_missing_search_folder_is_not_a_fault(tmp_path):
    video = _touch(tmp_path / "Movie.mkv")

    assert discover_subtitle_files(video, [tmp_path / "gone"]) == []
    assert pick_auto_subtitle(video, [tmp_path / "gone"]) is None


def test_file_checks_are_capped(tmp_path):
    video = _touch(tmp_path / "Movie.mkv")
    # many unrelated files, then the sidecar after the cap
    clutter = tmp_path / "clutter"
    clutter.mkdir()
    # names that sort before Movie.srt, so the cap is hit first
    for index in range(30):
        _touch(clutter / f"000{index:02d}.txt")
    sidecar = _touch(clutter / "Movie.srt")

    found = discover_subtitle_files(video, [clutter], max_files_checked=10)

    assert sidecar not in found
    assert len(found) == 0
