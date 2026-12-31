import json
from pathlib import Path

import pytest
from PyQt5.QtCore import QEvent
from PyQt5.QtWidgets import QApplication

from gridplayer.dialogs.about import AboutDialog
from gridplayer.main.init_cli import init_cli_args
from gridplayer.version import (
    __app_bugtracker_url__,
    __app_license_url__,
    __app_url__,
    __display_name__,
    __fork_version__,
)


@pytest.fixture
def dialog():
    dialog = AboutDialog(None)

    yield dialog

    dialog.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def _checked_in_build() -> dict:
    return json.loads(
        (Path(__file__).resolve().parents[1] / "gridplayer" / "BUILD.json").read_text(
            encoding="utf-8"
        )
    )


def test_it_shows_the_app(dialog):
    build = _checked_in_build()

    assert dialog.windowTitle() == "About"
    assert dialog.name.text() == __display_name__
    assert build["version"] == "0.2beta_rc2"
    assert build["version"] == __fork_version__
    assert build["version"] in dialog.version.text()
    assert "0.2beta_rc1" not in dialog.version.text()
    assert not dialog.logo.pixmap().isNull()


def test_cli_and_about_match_the_release(dialog, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["gridplayer", "--version"])
    with pytest.raises(SystemExit) as result:
        init_cli_args()

    release = _checked_in_build()["version"]
    assert result.value.code == 0
    assert capsys.readouterr().out.strip() == f"{__display_name__} {release}"
    assert dialog.version.text() == f"version {release}"


def test_about_reads_whatever_build_json_says(tmp_path, monkeypatch):
    path = tmp_path / "BUILD.json"
    path.write_text(json.dumps({"version": "rc-from-file"}), encoding="utf-8")
    monkeypatch.setattr("gridplayer.version.build_json_paths", lambda: [path])

    dialog = AboutDialog(None)
    try:
        assert dialog.version.text() == "version rc-from-file"
    finally:
        dialog.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def test_it_links_to_the_project(dialog):
    for url in (__app_url__, __app_bugtracker_url__, __app_license_url__):
        assert url in dialog.info.text()


def test_it_lists_what_it_was_built_with(dialog):
    attributions = dialog.attributions_box.toPlainText()

    for title in ("Python", "Qt", "VLC", "streamlink", "yt-dlp", "SponsorBlock"):
        assert title in attributions
    assert "Translations" not in attributions
    assert "crowdin.com" not in attributions.lower()
    assert "GridPlayer" in attributions


def test_it_keeps_upstream_credit_and_gpl(dialog):
    info = dialog.info.text()
    assert "GridPlayer" in info
    assert "vzhd1701" in info
    assert "GNU GPL" in info
