"""Let a windowed frozen exe print --version to a redirected stdout.

PyInstaller windowed builds have no console. A parent that captures stdout
(the installer smoke test) still passes that handle in. Write the version
there, and also to a console when one is attached, so both `Alabaster.exe
--version` in a terminal and a redirected capture see the line.
"""

from __future__ import annotations

import sys


class _VersionStream:
    def write(self, text: str) -> int:
        if text:
            _write_both(text.encode("utf-8"))
        return len(text)

    def flush(self) -> None:
        return None


def use_frozen_stdout() -> None:
    """Point sys.stdout at the inherited handle when this is a frozen Windows exe."""

    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    sys.stdout = _VersionStream()


def _write_both(payload: bytes) -> None:
    _write_inherited(payload)
    _write_console(payload)


def _kernel32():
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetStdHandle.argtypes = [ctypes.c_uint32]
    kernel32.GetStdHandle.restype = ctypes.c_void_p
    kernel32.WriteFile.argtypes = [
        ctypes.c_void_p,
        ctypes.c_char_p,
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_void_p,
    ]
    kernel32.WriteFile.restype = ctypes.c_int
    kernel32.AttachConsole.argtypes = [ctypes.c_uint32]
    kernel32.AttachConsole.restype = ctypes.c_int
    return kernel32


def _write_handle(kernel32, handle, payload: bytes) -> None:
    import ctypes

    if not handle or handle == ctypes.c_void_p(-1).value:
        return
    written = ctypes.c_uint32()
    kernel32.WriteFile(handle, payload, len(payload), ctypes.byref(written), None)


def _write_inherited(payload: bytes) -> None:
    kernel32 = _kernel32()
    _write_handle(
        kernel32, kernel32.GetStdHandle(0xFFFFFFF5), payload
    )  # STD_OUTPUT_HANDLE


def _write_console(payload: bytes) -> None:
    kernel32 = _kernel32()
    attach_parent = 0xFFFFFFFF
    if not kernel32.AttachConsole(attach_parent):
        return
    _write_handle(kernel32, kernel32.GetStdHandle(0xFFFFFFF5), payload)
