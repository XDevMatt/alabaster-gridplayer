"""Say a noisy VLC line once in a while, not every time.

VLC's Direct3D11 output says "SetThumbNailClip failed: 0x800706f4" each
time the taskbar thumbnail is touched: about 1,670 lines in 10 days of one
log, over 90% of what VLC said in it, pushing the lines that matter out of
the rotated files. It means nothing for playback.
"""

import time

NOISY_FRAGMENTS = ("SetThumbNailClip failed",)
EVERY_S = 60.0


class RepeatLimiter:
    def __init__(
        self, fragments=NOISY_FRAGMENTS, every_s=EVERY_S, clock=time.monotonic
    ):
        self._fragments = fragments
        self._every_s = every_s
        self._clock = clock
        self._last: dict[str, float] = {}
        self._skipped: dict[str, int] = {}

    def filter(self, message: str) -> str | None:
        """The message to log, with how many were left out since the last
        time, or None to leave this one out."""

        for fragment in self._fragments:
            if fragment in message:
                break
        else:
            return message

        now = self._clock()
        last = self._last.get(fragment)

        if last is not None and now - last < self._every_s:
            self._skipped[fragment] = self._skipped.get(fragment, 0) + 1
            return None

        self._last[fragment] = now
        skipped = self._skipped.pop(fragment, 0)

        if skipped:
            return f"{message} (and {skipped} more like it in the last minute)"

        return message
