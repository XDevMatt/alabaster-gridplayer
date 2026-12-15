"""Entries that name another computer are dropped before anything is looked at."""

import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from gridplayer.models.playlist import FORMAT_ID, Playlist
from gridplayer.models.video_uri import UnplayableUri, parse_uri
from gridplayer.utils.list_files import entry_uri, parse_m3u, parse_pls, parse_xspf
from gridplayer.utils.list_navigator import is_item_there
from gridplayer.utils.misc import is_remote_share

BASE = Path("/lists")

SHARES = [
    r"\\host\share\a.mp4",
    "//host/share/a.mp4",
    "file://host/share/a.mp4",
    "smb://host/share/a.mp4",
    r"\\?\UNC\host\share\a.mp4",
    r"\\.\UNC\evil\share\a.mp4",
    r"\\?\GLOBALROOT\Device\Mup\evil\share\a.mp4",
    r"\\?\Device\Mup\evil\share\a.mp4",
    r"\??\UNC\host\share\a.mp4",
    r"\??\GLOBALROOT\Device\Mup\evil\share\a.mp4",
    "//./UNC/evil/s/a.mp4",
    "file:////./UNC/evil/s/a.mp4",
    "file://./UNC/evil/s/a.mp4",
]


def _forbid_stat(monkeypatch):
    """Fail only if a path on another computer is looked at."""

    def guard(real):
        def wrapped(self, *args, **kwargs):
            if is_remote_share(os.fspath(self)):
                raise AssertionError(f"looked at {self}")
            return real(self, *args, **kwargs)

        return wrapped

    monkeypatch.setattr(Path, "is_file", guard(Path.is_file))
    monkeypatch.setattr(Path, "exists", guard(Path.exists))
    monkeypatch.setattr(Path, "stat", guard(Path.stat))


class TestParseUri:
    @pytest.mark.parametrize("entry", SHARES)
    def test_a_share_is_refused_without_being_looked_at(self, monkeypatch, entry):
        _forbid_stat(monkeypatch)

        with pytest.raises(UnplayableUri):
            parse_uri(entry, BASE)

    def test_a_drive_letter_is_a_local_path(self, monkeypatch):
        _forbid_stat(monkeypatch)

        assert not is_remote_share(r"Z:\clips\a.mp4")
        assert parse_uri(r"Z:\clips\a.mp4") == Path(r"Z:\clips\a.mp4").absolute()

    @pytest.mark.parametrize(
        "path",
        [r"\\?\C:\Videos\a.mp4", r"\\.\C:\Videos\a.mp4", r"\??\C:\Videos\a.mp4"],
    )
    def test_a_device_path_to_a_drive_is_local(self, path):
        assert not is_remote_share(path)

    def test_a_relative_name_beside_a_share_is_refused(self):
        with pytest.raises(UnplayableUri):
            parse_uri("a.mp4", base_dir=Path(r"\\nas\videos"))

    def test_an_allowed_link_is_kept(self):
        assert parse_uri("https://example.com/a.mp4") == "https://example.com/a.mp4"
        assert parse_uri("rtsp://cam/1") == "rtsp://cam/1"

    def test_a_local_file_url_stays_local(self, tmp_path):
        video = tmp_path / "My Movie.mp4"
        video.write_bytes(b"x")

        assert parse_uri(video.as_uri()) == video


class TestLists:
    @pytest.mark.parametrize("entry", SHARES)
    def test_an_entry_on_another_computer_is_left_out(self, monkeypatch, entry):
        _forbid_stat(monkeypatch)

        assert entry_uri(entry, BASE) is None

    def test_m3u_pls_and_xspf_drop_shares_and_keep_the_rest(self, monkeypatch):
        _forbid_stat(monkeypatch)
        m3u = "#EXTM3U\n\\\\host\\share\\a.mp4\nhttps://tv/1\nsmb://host/a.mp4\n"
        pls = "[playlist]\nFile1=//host/share/a.mp4\nFile2=http://radio/1\n"
        xspf = (
            '<?xml version="1.0"?>'
            "<playlist><trackList>"
            "<track><location>file://host/share/a.mp4</location></track>"
            "<track><location>udp://@239.0.0.1:1234</location></track>"
            "</trackList></playlist>"
        )

        assert [item.uri for item in parse_m3u(m3u, BASE).items] == ["https://tv/1"]
        assert [item.uri for item in parse_pls(pls, BASE).items] == ["http://radio/1"]
        assert [item.uri for item in parse_xspf(xspf, BASE).items] == [
            "udp://@239.0.0.1:1234"
        ]


class TestPlaylist:
    def test_gpls_drops_shares_and_keeps_a_playable_link(self, monkeypatch):
        _forbid_stat(monkeypatch)
        text = json.dumps(
            {
                "format": FORMAT_ID,
                "version": 1,
                "videos": [
                    {"uri": r"\\host\share\a.mp4"},
                    {"uri": "file://host/share/a.mp4"},
                    {"uri": "smb://host/a.mp4"},
                    {"uri": "https://example.com/a.mp4"},
                ],
            }
        )

        playlist = Playlist.parse(text)

        assert [video.uri for video in playlist.videos] == ["https://example.com/a.mp4"]

    def test_a_legacy_line_on_another_computer_is_left_out(self, monkeypatch):
        _forbid_stat(monkeypatch)

        playlist = Playlist.parse(
            "#GRIDPLAYER\n\\\\host\\share\\a.mp4\nhttp://example.com/a.mp4\n"
        )

        assert [video.uri for video in playlist.videos] == ["http://example.com/a.mp4"]

    def test_a_broken_file_url_drops_that_line_only(self):
        playlist = Playlist.parse(
            "#GRIDPLAYER\nfile://[abc\nhttp://example.com/a.mp4\n"
        )

        assert [video.uri for video in playlist.videos] == ["http://example.com/a.mp4"]

    def test_a_broken_file_url_in_json_drops_that_entry_only(self):
        text = json.dumps(
            {
                "format": FORMAT_ID,
                "version": 1,
                "videos": [
                    {"uri": "file://[abc"},
                    {"uri": "https://example.com/a.mp4"},
                ],
            }
        )

        playlist = Playlist.parse(text)

        assert [video.uri for video in playlist.videos] == ["https://example.com/a.mp4"]


def test_a_broken_file_url_does_not_abort_an_m3u():
    text = "#EXTM3U\nfile://[abc\nhttps://tv/1\n"

    assert [item.uri for item in parse_m3u(text, BASE).items] == ["https://tv/1"]


def test_walking_a_list_does_not_look_at_a_share(monkeypatch):
    _forbid_stat(monkeypatch)

    assert is_item_there(SimpleNamespace(uri=Path("//host/share/a.mp4"))) is False
