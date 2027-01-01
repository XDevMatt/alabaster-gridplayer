"""Portable mode keeps every data path inside portable_data.

Installed mode keeps Alabaster's own folder, never upstream GridPlayer's.
"""

import sys
from pathlib import Path

from PyQt5.QtCore import QStandardPaths

from gridplayer.params import env
from gridplayer.utils import app_dir
from gridplayer.utils.ytdl_cache import ytdl_cache_opts
from gridplayer.version import __settings_name__


def _portable_exe(tmp_path, monkeypatch):
    exe_dir = tmp_path / "GridPlayer-Alabaster-portable"
    exe_dir.mkdir()
    portable = exe_dir / app_dir.PORTABLE_APP_DIR
    portable.mkdir()
    monkeypatch.setattr(sys, "executable", str(exe_dir / "Alabaster.exe"))
    monkeypatch.setattr(env, "IS_WINDOWS", True)
    monkeypatch.setattr(env, "IS_PYINSTALLER", True)
    monkeypatch.delenv(app_dir.ENV_USER_DATA_DIR, raising=False)
    return portable


class TestPortable:
    def test_data_and_cache_stay_in_portable_data(self, tmp_path, monkeypatch):
        portable = _portable_exe(tmp_path, monkeypatch)

        assert app_dir.is_portable()
        assert app_dir.get_app_data_dir() == portable
        assert app_dir.get_app_cache_dir() == portable / "cache"

    def test_does_not_ask_qt_for_appdata(self, tmp_path, monkeypatch):
        portable = _portable_exe(tmp_path, monkeypatch)

        def _boom(*_args, **_kwargs):
            raise AssertionError("portable mode must not use QStandardPaths")

        monkeypatch.setattr(QStandardPaths, "writableLocation", _boom)

        assert app_dir.get_app_data_dir() == portable
        assert app_dir.get_app_cache_dir() == portable / "cache"

    def test_ytdlp_cache_stays_in_portable_data(self, tmp_path, monkeypatch):
        portable = _portable_exe(tmp_path, monkeypatch)

        opts = ytdl_cache_opts()

        assert Path(opts["cachedir"]) == portable / "cache" / "yt-dlp"
        assert Path(opts["cachedir"]).is_dir()

    def test_never_returns_upstream_gridplayer_folder(self, tmp_path, monkeypatch):
        portable = _portable_exe(tmp_path, monkeypatch)
        upstream = tmp_path / "AppData" / "vzhd1701" / "GridPlayer"
        upstream.mkdir(parents=True)
        (upstream / "settings.ini").write_text("from-upstream\n", encoding="utf-8")

        data = app_dir.get_app_data_dir()

        assert data == portable
        assert data.name != "GridPlayer"
        assert "GridPlayer" not in data.parts or data.name == "portable_data"


class TestInstalled:
    def test_qt_folder_named_gridplayer_is_rewritten(self, tmp_path, monkeypatch):
        monkeypatch.delenv(app_dir.ENV_USER_DATA_DIR, raising=False)
        monkeypatch.setattr(app_dir, "is_portable", lambda: False)

        upstream = tmp_path / "vzhd1701" / "GridPlayer"
        monkeypatch.setattr(
            QStandardPaths,
            "writableLocation",
            lambda _kind: str(upstream),
        )

        data = app_dir.get_app_data_dir()

        assert data == tmp_path / "vzhd1701" / __settings_name__
        assert data.is_dir()
        assert not (upstream / "settings.ini").exists()

    def test_alabaster_folder_is_left_alone(self, tmp_path, monkeypatch):
        monkeypatch.delenv(app_dir.ENV_USER_DATA_DIR, raising=False)
        monkeypatch.setattr(app_dir, "is_portable", lambda: False)

        alabaster = tmp_path / "vzhd1701" / __settings_name__
        monkeypatch.setattr(
            QStandardPaths,
            "writableLocation",
            lambda _kind: str(alabaster),
        )

        assert app_dir.get_app_data_dir() == alabaster
