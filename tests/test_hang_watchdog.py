"""A hang leaves its stacks in hang.log, once per hang."""

import pytest

from gridplayer.utils.hang_watchdog import HangWatchdog, open_capped


@pytest.fixture
def qapp():
    from PyQt5.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


class _Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def test_a_stall_is_reported_once_with_all_stacks(qapp, tmp_path):
    clock = _Clock()
    log = tmp_path / "hang.log"
    dog = HangWatchdog(log, stall_s=8, clock=clock)

    dog.tick()
    clock.now += 3
    assert dog.check() is False

    clock.now += 6
    assert dog.check() is True
    assert dog.check() is False

    clock.now += 4
    dog.tick()
    dog.stop()

    text = log.read_text(encoding="utf-8")
    assert text.count("GUI thread not responding") == 1
    assert "MainThread" in text or "Current thread" in text or "Thread 0x" in text
    assert "GUI thread back after 13.0 s" in text


def test_the_next_stall_is_reported_again(qapp, tmp_path):
    clock = _Clock()
    log = tmp_path / "hang.log"
    dog = HangWatchdog(log, stall_s=8, clock=clock)

    dog.tick()
    clock.now += 9
    assert dog.check() is True
    dog.tick()
    clock.now += 9
    assert dog.check() is True
    dog.stop()

    assert log.read_text(encoding="utf-8").count("not responding") == 2


def test_no_stall_writes_nothing(qapp, tmp_path):
    clock = _Clock()
    log = tmp_path / "hang.log"
    dog = HangWatchdog(log, stall_s=8, clock=clock)

    for _ in range(20):
        clock.now += 1
        dog.tick()
        assert dog.check() is False
    dog.stop()

    assert not log.exists()


def test_a_big_log_is_rolled_over(tmp_path):
    log = tmp_path / "hang.log"
    log.write_text("x" * 2000)

    with open_capped(log, max_bytes=1000) as f:
        f.write("new\n")

    assert log.read_text() == "new\n"
    assert (tmp_path / "hang.log.1").stat().st_size == 2000
