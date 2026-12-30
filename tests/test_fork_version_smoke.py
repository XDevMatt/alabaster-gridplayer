"""BUILD.json, the About dialog, and --version report the same Alabaster label."""

import json
import subprocess
import sys
from pathlib import Path

from PyQt5.QtCore import QEvent
from PyQt5.QtWidgets import QApplication

from gridplayer.dialogs.about import AboutDialog
from gridplayer.version import __display_name__

ROOT = Path(__file__).resolve().parents[1]
BUILD_JSON = ROOT / "gridplayer" / "BUILD.json"


def _build_json_version() -> str:
    data = json.loads(BUILD_JSON.read_text(encoding="utf-8"))
    version = data["version"]
    assert isinstance(version, str)
    version = version.strip()
    assert version
    return version


def _cli_version() -> str:
    result = subprocess.run(
        [sys.executable, "-m", "gridplayer", "--version"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        cwd=ROOT,
    )
    assert result.returncode == 0, result.stderr
    output = result.stdout.strip()
    prefix = f"{__display_name__} "
    assert output.startswith(prefix), output
    version = output[len(prefix) :]
    assert version
    assert " " not in version
    return version


def _about_version() -> str:
    dialog = AboutDialog(None)
    try:
        shown = dialog.version.text()
    finally:
        dialog.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    prefix = "version "
    assert shown.startswith(prefix), shown
    version = shown[len(prefix) :]
    assert version
    return version


def test_build_json_about_and_cli_report_the_same_version():
    build = _build_json_version()
    about = _about_version()
    cli = _cli_version()

    assert about == build
    assert cli == build
    assert about == cli
