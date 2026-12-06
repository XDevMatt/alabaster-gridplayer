"""Windows DPI awareness: ask for per-monitor v2, and say what the process got.

Qt 5.15 asks Windows for per-monitor *v1* awareness. In v1 the system's own
dialogs, the file and folder pickers among them, are laid out at the system
DPI, which is the primary monitor's at sign-in. With a 100% primary and a
300% laptop panel or 4K screen, a picker opens there at a third of its size.
Version 2 has Windows scale such dialogs for the monitor they are on, and it
has to be set before any window exists: the executable's manifest does it
(scripts/pyinstaller/alabaster.exe.manifest), and ensure_per_monitor_v2()
does it for a run from source.

A Windows compatibility setting for the program (Properties > Compatibility >
Change high DPI settings, or a value under HKCU\\Software\\Microsoft\\
Windows NT\\CurrentVersion\\AppCompatFlags\\Layers) overrides both. It is
read here and logged as a warning, since it also makes video windows
render at the wrong size on a scaled monitor.
"""

import ctypes
import logging
import os
import sys

# DPI_AWARENESS_CONTEXT handles are small negative integers
_UNAWARE = -1
_SYSTEM_AWARE = -2
_PER_MONITOR_AWARE = -3
_PER_MONITOR_AWARE_V2 = -4

# AppCompatFlags layer words that force a DPI mode on a program
FORCING_LAYER_WORDS = ("DPIUNAWARE", "HIGHDPIAWARE", "SYSTEMAWARE")

LAYER_HINT = (
    "Properties > Compatibility > Change high DPI settings: untick "
    '"Override high DPI scaling behavior"'
)


def compat_layer_forces_dpi(layer: str | None) -> bool:
    """Whether a __COMPAT_LAYER value (e.g. 'GdiDPIScaling DPIUnaware') pins
    the program's DPI mode."""
    words = (layer or "").upper().replace("~", " ").replace("^", " ").split()

    return any(word in FORCING_LAYER_WORDS for word in words)


def dpi_report(label: str, layer: str | None) -> tuple[int, str]:
    """(log level, message) for the DPI mode the process runs in."""
    forced = compat_layer_forces_dpi(layer)

    if label == "per-monitor v2" and not forced:
        return logging.INFO, f"DPI awareness: {label}"

    if forced:
        return (
            logging.WARNING,
            (
                f"DPI awareness: {label}, with a Windows compatibility override "
                f"(__COMPAT_LAYER={layer!r}). Dialogs and video windows can come "
                f"out blurry, tiny or the wrong size on a scaled monitor. To clear "
                f"it: {LAYER_HINT}."
            ),
        )

    return (
        logging.WARNING,
        (
            f"DPI awareness: {label}, not per-monitor v2. File pickers and other "
            f"system dialogs can open at the wrong size on a scaled monitor."
        ),
    )


def _user32():
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    user32.SetProcessDpiAwarenessContext.restype = ctypes.c_bool
    user32.GetThreadDpiAwarenessContext.argtypes = []
    user32.GetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    user32.AreDpiAwarenessContextsEqual.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    user32.AreDpiAwarenessContextsEqual.restype = ctypes.c_bool

    return user32


def ensure_per_monitor_v2() -> bool:
    """Ask for per-monitor v2 before the first window. False where it did not
    change anything: not Windows, or the manifest or a compatibility setting
    already decided."""
    if sys.platform != "win32":
        return False

    try:
        return bool(
            _user32().SetProcessDpiAwarenessContext(
                ctypes.c_void_p(_PER_MONITOR_AWARE_V2)
            )
        )
    except (OSError, AttributeError):
        return False


def awareness_label() -> str:
    """The process's DPI mode now, or 'unknown'."""
    if sys.platform != "win32":
        return "unknown"

    try:
        user32 = _user32()
        current = user32.GetThreadDpiAwarenessContext()

        for value, label in (
            (_PER_MONITOR_AWARE_V2, "per-monitor v2"),
            (_PER_MONITOR_AWARE, "per-monitor"),
            (_SYSTEM_AWARE, "system"),
            (_UNAWARE, "unaware"),
        ):
            if user32.AreDpiAwarenessContextsEqual(current, ctypes.c_void_p(value)):
                return label
    except (OSError, AttributeError):
        pass

    return "unknown"


def log_dpi_awareness(log: logging.Logger) -> None:
    """One line in the log: the DPI mode, a warning if it is not the right one."""
    if sys.platform != "win32":
        return

    level, message = dpi_report(awareness_label(), os.environ.get("__COMPAT_LAYER"))

    log.log(level, message)


def screen_lines(screens) -> list[str]:
    """One line per screen: name, size, and the scale Qt uses on it."""
    lines = []

    for screen in screens:
        geometry = screen.geometry()
        ratio = screen.devicePixelRatio()

        lines.append(
            f"Screen {screen.name()}: {geometry.width()}x{geometry.height()} "
            f"(device independent), scale {ratio:g}, "
            f"{round(screen.logicalDotsPerInch())} logical DPI"
        )

    return lines
