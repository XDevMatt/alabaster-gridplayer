"""A video driver is released without the screen thread waiting for it."""

import threading
import time

import pytest

from gridplayer.vlc_player.async_release import PendingReleases, wait_ready


@pytest.fixture
def qapp():
    from PyQt5.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


class _Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class _Driver:
    cleanup_can_abandon = True

    def __init__(self):
        self.done = False
        self.finished = 0

    def cleanup_start(self):
        pass

    def cleanup_is_done(self):
        return self.done

    def cleanup_finish(self):
        self.finished += 1


def test_it_does_not_wait_and_calls_back_once_the_release_is_done(qapp):
    clock = _Clock()
    releases = PendingReleases(clock=clock)
    driver = _Driver()
    called = []

    releases.add(driver, lambda: called.append(1))

    assert called == []
    assert len(releases) == 1

    driver.done = True
    releases.poll()

    assert called == [1]
    assert driver.finished == 1
    assert len(releases) == 0


def test_a_release_that_can_be_given_up_on_is_after_the_timeout(qapp):
    clock = _Clock()
    releases = PendingReleases(clock=clock)
    driver = _Driver()
    called = []

    releases.add(driver, lambda: called.append(1), timeout_s=5)
    clock.now = 6
    releases.poll()

    assert called == [1]
    assert driver.finished == 1


def test_a_thread_that_must_end_first_is_kept_past_the_timeout(qapp):
    clock = _Clock()
    releases = PendingReleases(clock=clock)
    driver = _Driver()
    driver.cleanup_can_abandon = False
    called = []

    releases.add(driver, lambda: called.append(1), timeout_s=5)
    clock.now = 60
    releases.poll()

    assert called == []
    assert len(releases) == 1

    driver.done = True
    releases.poll()

    assert called == [1]


def test_asking_twice_for_one_driver_finishes_it_once(qapp):
    releases = PendingReleases(clock=_Clock())
    driver = _Driver()
    called = []

    releases.add(driver, lambda: called.append("a"))
    releases.add(driver, lambda: called.append("b"))
    driver.done = True
    releases.poll()

    assert called == ["a", "b"]
    assert driver.finished == 1


def test_a_failing_callback_does_not_stop_the_others(qapp):
    releases = PendingReleases(clock=_Clock())
    one, two = _Driver(), _Driver()
    called = []

    def boom():
        raise RuntimeError

    releases.add(one, boom)
    releases.add(two, lambda: called.append(2))
    one.done = two.done = True
    releases.poll()

    assert called == [2]


def test_drain_waits_for_what_is_left_but_not_forever(qapp):
    releases = PendingReleases()
    driver = _Driver()
    releases.add(driver)

    threading.Timer(0.1, lambda: setattr(driver, "done", True)).start()
    start = time.monotonic()
    releases.drain(timeout_s=3)

    assert len(releases) == 0
    assert time.monotonic() - start < 2

    stuck = _Driver()
    releases.add(stuck)
    start = time.monotonic()
    releases.drain(timeout_s=0.2)

    assert len(releases) == 1
    assert time.monotonic() - start < 1


def test_wait_ready_returns_when_the_event_is_set():
    event = threading.Event()
    event.set()

    assert wait_ready(event, lambda: True) is True


def test_wait_ready_gives_up_when_the_thread_died():
    start = time.monotonic()

    assert wait_ready(threading.Event(), lambda: False, timeout_s=30) is False
    assert time.monotonic() - start < 1


def test_wait_ready_gives_up_at_the_timeout():
    assert wait_ready(threading.Event(), lambda: True, timeout_s=0.2) is False
