import logging
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

import pytest

from gridplayer.utils import win32_dpi
from gridplayer.utils.win32_dpi import (
    compat_layer_forces_dpi,
    dpi_report,
    log_dpi_awareness,
    screen_lines,
)

ROOT = Path(__file__).parent.parent


@pytest.mark.parametrize(
    "layer",
    [
        "GdiDPIScaling DPIUnaware",
        "~ GDIDPISCALING DPIUNAWARE",
        "~ PERPROCESSSYSTEMDPIFORCEOFF GDIDPISCALING DPIUNAWARE",
        "~ HIGHDPIAWARE",
        "SYSTEMAWARE",
    ],
)
def test_layer_that_pins_the_dpi_mode_is_seen(layer):
    assert compat_layer_forces_dpi(layer)


@pytest.mark.parametrize(
    "layer", [None, "", "WIN8RTM", "~ REGISTERAPPRESTART", "^ WIN8RTM"]
)
def test_layer_that_does_not_is_ignored(layer):
    assert not compat_layer_forces_dpi(layer)


def test_per_monitor_v2_is_only_info():
    level, message = dpi_report("per-monitor v2", None)

    assert level == logging.INFO
    assert "per-monitor v2" in message


def test_forced_unaware_is_a_warning_that_says_how_to_clear_it():
    level, message = dpi_report("unaware", "GdiDPIScaling DPIUnaware")

    assert level == logging.WARNING
    assert "__COMPAT_LAYER" in message
    assert "DPIUnaware" in message
    assert "Change high DPI settings" in message


def test_forced_even_when_the_process_reports_v2():
    level, _ = dpi_report("per-monitor v2", "~ DPIUNAWARE")

    assert level == logging.WARNING


@pytest.mark.parametrize("label", ["unaware", "system", "per-monitor", "unknown"])
def test_any_other_mode_is_a_warning(label):
    level, message = dpi_report(label, None)

    assert level == logging.WARNING
    assert label in message


def test_startup_logs_the_forced_override_as_a_warning(monkeypatch, caplog):
    monkeypatch.setattr(win32_dpi.sys, "platform", "win32")
    monkeypatch.setattr(win32_dpi, "awareness_label", lambda: "unaware")
    monkeypatch.setenv("__COMPAT_LAYER", "GdiDPIScaling DPIUnaware")

    with caplog.at_level(logging.INFO, logger="DPI"):
        log_dpi_awareness(logging.getLogger("DPI"))

    assert [r.levelno for r in caplog.records] == [logging.WARNING]
    assert "DPIUnaware" in caplog.records[0].getMessage()


def test_startup_logs_nothing_off_windows(monkeypatch, caplog):
    monkeypatch.setattr(win32_dpi.sys, "platform", "linux")
    monkeypatch.setenv("__COMPAT_LAYER", "DPIUNAWARE")

    with caplog.at_level(logging.DEBUG, logger="DPI"):
        log_dpi_awareness(logging.getLogger("DPI"))

    assert not caplog.records


def test_asking_for_v2_off_windows_does_nothing(monkeypatch):
    monkeypatch.setattr(win32_dpi.sys, "platform", "linux")

    assert win32_dpi.ensure_per_monitor_v2() is False
    assert win32_dpi.awareness_label() == "unknown"


def test_screen_lines_give_the_scale_of_each_screen():
    def screen(name, w, h, ratio, dpi):
        return SimpleNamespace(
            name=lambda: name,
            geometry=lambda: SimpleNamespace(width=lambda: w, height=lambda: h),
            devicePixelRatio=lambda: ratio,
            logicalDotsPerInch=lambda: dpi,
        )

    lines = screen_lines(
        [
            screen("DISPLAY1", 3440, 1440, 1.0, 96.0),
            screen("DISPLAY2", 1280, 720, 3.0, 288.0),
        ]
    )

    assert lines == [
        "Screen DISPLAY1: 3440x1440 (device independent), scale 1, 96 logical DPI",
        "Screen DISPLAY2: 1280x720 (device independent), scale 3, 288 logical DPI",
    ]


def test_the_exe_manifest_asks_for_per_monitor_v2():
    manifest = ET.parse(ROOT / "scripts/pyinstaller/alabaster.exe.manifest").getroot()
    text = {el.tag.rsplit("}", 1)[-1]: (el.text or "") for el in manifest.iter()}

    assert text["dpiAwareness"].startswith("PerMonitorV2")
    assert text["dpiAware"] == "true/pm"
    assert text["longPathAware"] == "true"


def test_the_spec_builds_the_exe_with_that_manifest():
    spec = (ROOT / "scripts/pyinstaller/pyinstaller_win.spec").read_text()

    assert "alabaster.exe.manifest" in spec
    assert "name=EXE_NAME" in spec
    assert 'EXE_NAME = "{APP_EXE_NAME}"' in spec
