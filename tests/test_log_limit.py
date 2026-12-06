from gridplayer.vlc_player.log_limit import RepeatLimiter

NOISE = "direct3d11: SetThumbNailClip failed: 0x800706f4"


class _Clock:
    now = 0.0

    def __call__(self):
        return self.now


def test_other_lines_always_pass():
    limiter = RepeatLimiter()

    assert (
        limiter.filter("main: buffer deadlock prevented")
        == "main: buffer deadlock prevented"
    )
    assert (
        limiter.filter("main: buffer deadlock prevented")
        == "main: buffer deadlock prevented"
    )


def test_the_noisy_line_is_said_once_a_minute_with_what_was_left_out():
    clock = _Clock()
    limiter = RepeatLimiter(clock=clock)

    assert limiter.filter(NOISE) == NOISE
    assert limiter.filter(NOISE) is None
    assert limiter.filter(NOISE) is None

    clock.now = 61

    assert limiter.filter(NOISE) == f"{NOISE} (and 2 more like it in the last minute)"
    assert limiter.filter(NOISE) is None
