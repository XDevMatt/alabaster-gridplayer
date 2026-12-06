"""Let a video driver go without the screen thread waiting for it.

Releasing VLC's video output takes a moment, and with a hardware output it
can need the very window the screen thread owns. The old code blocked the
screen thread on that: up to 5 s per cell for the VLC-process decoders, with
no limit at all for the single-process ones (a QThread.wait). While it
waited, nothing could answer the window messages VLC's side was sending it,
so the release could only end when the wait ran out: the "not responding"
freezes (Windows Event 1002) and the "Timed out waiting for VLC player to
release the video window" lines in the logs.

Here the screen thread only starts the release, and a timer on it asks every
few milliseconds whether it is done. Nothing is waited for.

The registry holds the drivers itself, since the cell that owned one may be
closed, and its Qt side deleted, before the release ends.
"""

import logging
import time

from PyQt5 import sip
from PyQt5.QtCore import QObject, QTimer

POLL_MS = 25
# a release that has not ended by now is given up on, where giving up is safe
RELEASE_TIMEOUT_S = 5.0
# at exit, how long all that are left may take altogether
DRAIN_TIMEOUT_S = 8.0
# a single-process player starts VLC on its own thread, and the cell waits
# for that; the most it may take
INIT_TIMEOUT_S = 60.0

_log = logging.getLogger(__name__)


class _Pending:
    def __init__(self, driver, on_done, timeout_s, clock):
        self.driver = driver
        self.on_done = [] if on_done is None else [on_done]
        self.deadline = clock() + timeout_s
        self.has_timed_out = False


class PendingReleases(QObject):
    def __init__(self, clock=time.monotonic, parent=None):
        super().__init__(parent)

        self._clock = clock
        self._pending: list[_Pending] = []

        self._timer = QTimer(self)
        self._timer.setInterval(POLL_MS)
        self._timer.timeout.connect(self.poll)

    def __len__(self):
        return len(self._pending)

    def add(self, driver, on_done=None, timeout_s=RELEASE_TIMEOUT_S):
        """Wait, without blocking, for a driver whose cleanup_start has been
        called; on_done() is called, on the screen thread, once it has gone.
        Asked again for one already waited on, it adds its on_done."""

        for item in self._pending:
            if item.driver is driver:
                if on_done is not None:
                    item.on_done.append(on_done)
                return

        self._pending.append(_Pending(driver, on_done, timeout_s, self._clock))
        self.poll()

        if self._pending:
            self._timer.start()

    def poll(self):
        still = []

        for item in self._pending:
            if self._is_finished(item):
                self._finish(item)
            else:
                still.append(item)

        self._pending = still

        if not still:
            self._timer.stop()

    def drain(self, timeout_s=DRAIN_TIMEOUT_S):
        """At exit, where there is nothing left to keep responsive: wait for
        what is left, for as long as the timeout allows."""

        end = self._clock() + timeout_s

        while self._pending and self._clock() < end:
            self.poll()
            time.sleep(POLL_MS / 1000)

        self.poll()

        if self._pending:
            _log.warning("%d video release(s) unfinished at exit", len(self._pending))

    def _is_finished(self, item) -> bool:
        driver = item.driver

        if driver.cleanup_is_done():
            return True

        if item.has_timed_out or self._clock() < item.deadline:
            return False

        item.has_timed_out = True

        _log.warning(
            "%s still releasing its video window after the timeout",
            type(driver).__name__,
        )

        # one whose thread must end first is waited for on, quietly
        return driver.cleanup_can_abandon

    def _finish(self, item):
        try:
            item.driver.cleanup_finish()
        except Exception:
            _log.exception("Finishing a video release failed")

        for on_done in item.on_done:
            try:
                on_done()
            except Exception:  # noqa: PERF203
                _log.exception("After a video release failed")


_releases: PendingReleases | None = None


def releases() -> PendingReleases:
    global _releases

    if _releases is None:
        _releases = PendingReleases()

    return _releases


def release_async(driver, on_done=None, timeout_s=RELEASE_TIMEOUT_S):
    releases().add(driver, on_done, timeout_s)


def wait_ready(
    event, is_alive, timeout_s=INIT_TIMEOUT_S, what="video player", poll_s=0.05
) -> bool:
    """Wait for a player thread to say it is up, for no longer than the
    timeout and not once its thread has died: one that fails on its way up
    never says so, and the wait this replaces then never ended."""

    end = time.monotonic() + timeout_s

    while not event.wait(poll_s):
        if not is_alive():
            _log.error("The %s thread ended before it was ready", what)
            return False

        if time.monotonic() >= end:
            _log.error("The %s was not ready after %.0f s", what, timeout_s)
            return False

    return True


def drain(timeout_s=DRAIN_TIMEOUT_S):
    if _releases is not None:
        _releases.drain(timeout_s)


def delete_later(obj):
    """obj.deleteLater(), unless its Qt side is already gone."""

    if not sip.isdeleted(obj):
        obj.deleteLater()
