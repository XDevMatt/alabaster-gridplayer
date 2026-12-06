"""Renaming a manually added subtitle so its name matches the video."""

from pathlib import Path

from gridplayer.utils.external_subtitles import (
    language_suffix_for_rename,
    rename_subtitle_to_match_video,
    suggested_matching_name,
    unique_destination,
)


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("1\n", encoding="utf-8")
    return path


def test_an_already_matching_name_is_left_alone(tmp_path):
    video = tmp_path / "Movie.mkv"
    assert suggested_matching_name(video, tmp_path / "Movie.srt") is None
    assert suggested_matching_name(video, tmp_path / "Movie.en.srt") is None
    assert suggested_matching_name(video, tmp_path / "Movie-en.srt") is None


def test_a_plain_file_is_renamed_to_the_video_stem(tmp_path):
    video = tmp_path / "Movie.mkv"
    assert suggested_matching_name(video, tmp_path / "Other.srt") == "Movie.srt"


def test_a_language_tag_is_kept(tmp_path):
    video = tmp_path / "Show.mkv"
    assert suggested_matching_name(video, tmp_path / "Film.en.srt") == "Show.en.srt"
    assert suggested_matching_name(video, tmp_path / "Film-en.srt") == "Show.en.srt"
    assert (
        suggested_matching_name(video, tmp_path / "Film.en.forced.srt")
        == "Show.en.forced.srt"
    )
    assert language_suffix_for_rename(tmp_path / "Film.en.srt") == "en"
    assert language_suffix_for_rename(tmp_path / "random.srt") is None


def test_rename_writes_the_new_name_and_leaves_the_old_path_gone(tmp_path):
    video = _touch(tmp_path / "Movie.mkv")
    subtitle = _touch(tmp_path / "Other.srt")

    renamed = rename_subtitle_to_match_video(video, subtitle)

    assert renamed == tmp_path / "Movie.srt"
    assert renamed.is_file()
    assert not subtitle.exists()


def test_an_existing_file_is_not_overwritten(tmp_path):
    directory = tmp_path
    taken = _touch(directory / "Movie.srt")
    taken.write_text("keep\n", encoding="utf-8")

    dest = unique_destination(directory, "Movie.srt")
    assert dest == directory / "Movie-2.srt"

    video = _touch(directory / "Movie.mkv")
    subtitle = _touch(directory / "Other.srt")
    renamed = rename_subtitle_to_match_video(video, subtitle)

    assert renamed == directory / "Movie-2.srt"
    assert taken.read_text(encoding="utf-8") == "keep\n"
    assert renamed.is_file()
    assert not subtitle.exists()


def test_rename_is_a_no_op_when_the_name_already_matches(tmp_path):
    video = _touch(tmp_path / "Movie.mkv")
    subtitle = _touch(tmp_path / "Movie.en.srt")

    assert rename_subtitle_to_match_video(video, subtitle) == subtitle
    assert subtitle.is_file()
