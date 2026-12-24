"""The context menu stays open while the cells go on to their next files."""

from types import SimpleNamespace

import pytest
from PyQt5.QtCore import QCoreApplication

from gridplayer.utils import menu_deferral
from gridplayer.widgets.video_block import VideoBlock


@pytest.fixture(autouse=True)
def _app_and_clean_state():
    from PyQt5.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    menu_deferral._held.clear()
    menu_deferral._open_menus = 0
    yield
    menu_deferral._held.clear()
    menu_deferral._open_menus = 0


def _flush():
    QCoreApplication.processEvents()
    QCoreApplication.processEvents()


def test_nothing_is_held_while_no_menu_is_open():
    ran = []

    assert menu_deferral.hold_while_menu_open(object(), lambda: ran.append(1)) is False
    assert ran == []


def test_a_load_is_held_until_the_menu_closes_then_runs_once():
    ran = []
    cell = object()

    menu_deferral.menu_opened()
    assert menu_deferral.hold_while_menu_open(cell, lambda: ran.append("a")) is True
    assert menu_deferral.hold_while_menu_open(cell, lambda: ran.append("b")) is True
    _flush()
    assert ran == []

    menu_deferral.menu_closed()
    _flush()

    assert ran == ["b"]


def test_every_cell_gets_its_turn():
    ran = []

    menu_deferral.menu_opened()
    for name in "xyz":
        menu_deferral.hold_while_menu_open(name, lambda n=name: ran.append(n))
    menu_deferral.menu_closed()
    _flush()

    assert sorted(ran) == ["x", "y", "z"]


def test_a_menu_opened_again_before_the_release_holds_them_still():
    ran = []

    menu_deferral.menu_opened()
    menu_deferral.hold_while_menu_open("c", lambda: ran.append(1))
    menu_deferral.menu_closed()
    menu_deferral.menu_opened()
    _flush()

    assert ran == []

    menu_deferral.menu_closed()
    _flush()

    assert ran == [1]


def test_a_failing_held_load_does_not_stop_the_rest():
    ran = []

    def boom():
        raise RuntimeError

    menu_deferral.menu_opened()
    menu_deferral.hold_while_menu_open("a", boom)
    menu_deferral.hold_while_menu_open("b", lambda: ran.append("b"))
    menu_deferral.menu_closed()
    _flush()

    assert ran == ["b"]


def test_putting_another_file_in_with_the_menu_open_is_held():
    held = []
    video = object()
    cell = SimpleNamespace(
        is_closing=False,
        _set_video_if_alive=lambda vp: held.append(vp),
    )

    menu_deferral.menu_opened()
    VideoBlock.set_video(cell, video)
    menu_deferral.menu_closed()
    _flush()

    assert held == [video]


def test_a_reload_with_the_menu_open_is_held():
    held = []
    cell = SimpleNamespace(
        video_params=object(),
        is_closing=False,
        _reload_if_alive=lambda: held.append("reload"),
    )

    menu_deferral.menu_opened()
    VideoBlock.reload(cell)
    menu_deferral.menu_closed()
    _flush()

    assert held == ["reload"]


def test_a_cell_starting_a_load_with_the_menu_open_does_not_start_it():
    held = []
    # any other attribute is an AttributeError: the load did not begin
    cell = SimpleNamespace(_start_load_if_alive=lambda: held.append("later"))

    menu_deferral.menu_opened()
    VideoBlock._start_load(cell)
    menu_deferral.menu_closed()
    _flush()

    assert held == ["later"]
