"""Double-click: title strip is Single Mode, picture is Fit / Fill."""

from types import SimpleNamespace

import pytest
from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt5.QtGui import QMouseEvent
from PyQt5.QtWidgets import QApplication

from gridplayer.params.static import VideoCellViewMode
from gridplayer.utils.keymap import default_keymap
from gridplayer.widgets.video_block import VideoBlock
from gridplayer.widgets.video_block_view import ViewControl


@pytest.fixture(scope="module", autouse=True)
def _qapp():
    return QApplication.instance() or QApplication([])


def _double_click(button=Qt.LeftButton):
    return QMouseEvent(
        QEvent.MouseButtonDblClick,
        QPointF(0, 0),
        QPointF(QPoint(10, 10)),
        button,
        button,
        Qt.NoModifier,
    )


def _release():
    return QMouseEvent(
        QEvent.MouseButtonRelease,
        QPointF(0, 0),
        QPointF(QPoint(10, 10)),
        Qt.LeftButton,
        Qt.LeftButton,
        Qt.NoModifier,
    )


def _block(mocker, *, is_on_title):
    block = mocker.Mock()
    block._ctx = SimpleNamespace(
        is_disable_mouse_click_events=False,
        commands=mocker.Mock(),
        actions_manager=mocker.Mock(),
    )
    block._ctx.actions_manager.action_for_mouse_sequence.return_value = "Play / Pause"
    block.overlay.is_title_at.return_value = is_on_title
    block._dispatch_mouse_action.return_value = True
    block._swallow_next_release = False
    block._pause_before_click = False
    block._click_toggled_pause = True
    block.video_params = SimpleNamespace(is_paused=False)
    block.is_pause_wanted = True
    block._undo_click_play_pause = lambda: VideoBlock._undo_click_play_pause(block)
    block._click_is_play_pause = lambda event: VideoBlock._click_is_play_pause(
        block, event
    )
    return block


def test_default_double_click_is_fit_fill_not_single_mode():
    defaults = default_keymap()
    assert defaults["View Mode Fit / Fill"] == ["Double Click", "W"]
    assert "Double Click" not in defaults["Single Mode ON / OFF"]


def test_double_click_on_the_picture_still_goes_through_the_keymap(mocker):
    block = _block(mocker, is_on_title=False)

    VideoBlock.mouseDoubleClickEvent(block, _double_click())

    block._ctx.commands.toggle_single_video_for.assert_not_called()
    block._dispatch_mouse_action.assert_called_once()


def test_double_click_undoes_the_play_pause_from_the_first_click(mocker):
    block = _block(mocker, is_on_title=False)

    VideoBlock.mouseDoubleClickEvent(block, _double_click())

    block.set_pause.assert_called_once_with(False)
    block.sync_pause.emit.assert_called_once_with(False)


def test_the_release_after_a_double_click_does_not_toggle_again(mocker):
    block = _block(mocker, is_on_title=False)
    block._swallow_next_release = True
    block._dispatch_mouse_action.reset_mock()

    VideoBlock.mouseReleaseEvent(block, _release())

    block._dispatch_mouse_action.assert_not_called()
    assert block._swallow_next_release is False


def test_toggle_fit_fill_swaps_fit_and_fill():
    block = SimpleNamespace(
        video_params=SimpleNamespace(cell_view_mode=VideoCellViewMode.FILL),
        video_driver=SimpleNamespace(set_cell_view_mode=lambda mode: seen.append(mode)),
        is_video_initialized=True,
    )
    seen = []
    view = ViewControl(block)

    view.toggle_fit_fill()
    assert block.video_params.cell_view_mode is VideoCellViewMode.FIT
    view.toggle_fit_fill()
    assert block.video_params.cell_view_mode is VideoCellViewMode.FILL
    assert seen == [VideoCellViewMode.FIT, VideoCellViewMode.FILL]
