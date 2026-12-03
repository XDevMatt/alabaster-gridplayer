"""Evidence for crashes and hangs the main log cannot see.

A hang leaves nothing in gridplayer.log: the GUI thread that would log is
the one stuck, and Windows only says the app "stopped interacting" (Event
1002, three times on 12-01-2026). A crash inside VLC or Qt code in this
process ends it before the excepthook runs. So:

- crash-native.log: faulthandler's stacks of every thread at a fatal
  error (access violation and the like) in this process.
- hang.log: the stacks of every thread once the GUI thread has not come
  back to its event loop for STALL_S seconds, and how long it was out
  once it is back.

Both are plain text next to gridplayer.log, and kept small.
"""

import faulthandler
import logging
import threading
import time
from pathlib import Path

from PyQt5.QtCore import QObject, QTimer

STALL_S = 8.0
TICK_MS = 500
CHECK_S = 1.0
MAX_LOG_BYTES = 1024 * 1024

_log = logging.getLogger(__name__)


def open_capped(path: Path, max_bytes: int = MAX_LOG_BYTES):
    """Open a log to append to, keeping one older copy once it gets big."""

    path.parent.mkdir(parents=True, exist_ok=True)

    if path.is_file() and path.stat().st_size > max_bytes:
        old = path.with_suffix(path.suffix + ".1")
        old.unlink(missing_ok=True)
        path.replace(old)

    return path.open("a", encoding="utf-8", buffering=1)


class HangWatchdog(QObject):
    def __init__(
        self,
        log_path: Path,
        stall_s: float = STALL_S,
        clock=time.monotonic,
        parent=None,
    ):
        super().__init__(parent)

        self._log_path = log_path
        self._stall_s = stall_s
        self._clock = clock

        self._last_tick = clock()
        self._stall_reported_at: float | None = None
        self._file = None

        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

        self._timer = QTimer(self)
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self.tick)

    def start(self):
        self._last_tick = self._clock()
        self._timer.start()

        self._thread = threading.Thread(
            target=self._watch, name="HangWatchdog", daemon=True
        )
        self._thread.start()

    def stop(self):
        self._timer.stop()
        self._stop.set()

        if self._file is not None:
            self._file.close()
            self._file = None

    def tick(self):
        """On the GUI thread: it is back in its event loop."""

        now = self._clock()

        if self._stall_reported_at is not None:
            out_s = now - self._last_tick
            self._write(f"GUI thread back after {out_s:.1f} s\n\n")
            self._stall_reported_at = None

        self._last_tick = now

    def check(self) -> bool:
        """On the watchdog thread: report a stall once. True if it did."""

        if self._stall_reported_at is not None:
            return False

        out_s = self._clock() - self._last_tick

        if out_s < self._stall_s:
            return False

        self._stall_reported_at = self._clock()

        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        self._write(
            f"=== {stamp} GUI thread not responding for {out_s:.1f} s,"
            " stacks of all threads:\n"
        )

        if self._file is not None:
            faulthandler.dump_traceback(file=self._file, all_threads=True)
            self._file.flush()

        _log.error(
            "Not responding for %.0f s; thread stacks in %s",
            out_s,
            self._log_path.name,
        )

        return True

    def _watch(self):
        while not self._stop.wait(CHECK_S):
            try:
                self.check()
            except Exception:  # noqa: PERF203 never take the app down from here
                _log.debug("Hang watchdog check failed", exc_info=True)

    def _write(self, text: str):
        try:
            if self._file is None:
                self._file = open_capped(self._log_path)
            self._file.write(text)
            self._file.flush()
        except OSError:
            _log.debug("Cannot write %s", self._log_path, exc_info=True)


_native_crash_file = None


def enable_native_crash_log(log_path: Path):
    """faulthandler into crash-native.log, for the life of the process."""

    global _native_crash_file

    try:
        _native_crash_file = open_capped(log_path)
        faulthandler.enable(file=_native_crash_file, all_threads=True)
    except (OSError, RuntimeError):
        _log.debug("Cannot enable the native crash log", exc_info=True)
