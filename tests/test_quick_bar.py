"""The Quick Bar: discrete buttons, playlist vs Defaults, no sliders."""

from types import SimpleNamespace

import pytest
from PyQt5.QtWidgets import QApplication, QSlider, QWidget

from gridplayer.params.static import GridMode, VideoCellViewMode
from gridplayer.player.managers.grid import GridManager
from gridplayer.playlist_settings import PlaylistSettings
from gridplayer.settings import Settings, _default_settings
from gridplayer.widgets.quick_bar import QuickBar


@pytest.fixture(scope="module", autouse=True)
def _qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _settings_get(mocker):
    mocker.patch.object(Settings(), "get", side_effect=_default_settings.__getitem__)
    mocker.patch.object(Settings(), "set")
    PlaylistSettings().clear()
    yield
    PlaylistSettings().clear()


def test_the_quick_bar_has_no_range_sliders():
    bar = QuickBar()
    assert bar.findChildren(QSlider) == []
    bar.close()


def test_scope_buttons_say_playlist_or_defaults():
    bar = QuickBar()
    bar.show()
    QApplication.processEvents()

    assert bar.writes_defaults is False
    assert "Playlist" in bar._scope_label.text()

    bar.btn_defaults.click()
    assert bar.writes_defaults is True
    assert "Defaults" in bar._scope_label.text()

    bar.btn_playlist.click()
    assert bar.writes_defaults is False
    bar.close()


def test_fit_fill_and_rotate_are_plain_buttons():
    bar = QuickBar()
    labels = {bar.btn_fit.text(), bar.btn_fill.text(), bar.btn_rotate.text()}
    assert labels == {"Fit", "Fill", "Rotate"}
    bar.close()


class _Blocks:
    def __init__(self, ids):
        self.video_ids = list(ids)

    def __bool__(self):
        return bool(self.video_ids)

    def __iter__(self):
        return iter(())


def _grid():
    parent = QWidget()
    ctx = SimpleNamespace(
        video_blocks=_Blocks([]),
        is_shuffle_on_load=False,
        is_single_mode=False,
        commands=SimpleNamespace(remove_video_blocks=lambda *_a, **_k: None),
        grid_writes_defaults=False,
    )
    manager = GridManager(context=ctx, parent=parent)
    manager._keep_parent = parent
    return manager


def test_a_preset_makes_a_fixed_grid():
    manager = _grid()

    assert manager.cmd_apply_grid_preset(3, 1) is True
    assert manager._mode is GridMode.FIXED
    assert manager._grid_layout.max_cols == 3
    assert manager._grid_layout.max_rows == 1


def test_defaults_scope_writes_the_player_defaults(mocker):
    manager = _grid()
    manager._ctx.grid_writes_defaults = True
    setter = mocker.patch.object(Settings(), "set")

    manager.cmd_apply_grid_preset(2, 2)

    written = {call.args[0] for call in setter.call_args_list}
    assert "playlist/grid_mode" in written
    assert "playlist/grid_cols" in written
    assert PlaylistSettings().get("playlist/grid_cols") == 2


def test_refresh_checks_fit_on_the_active_cell():
    bar = QuickBar()
    commands = SimpleNamespace(
        is_grid_fixed=lambda: False,
        grid_cols=lambda: 2,
        grid_rows=lambda: 2,
        is_auto_rotate=lambda: False,
    )
    active = SimpleNamespace(
        video_params=SimpleNamespace(cell_view_mode=VideoCellViewMode.FIT)
    )

    bar.refresh_from_player(commands, active)

    assert bar.btn_fit.isChecked()
    assert not bar.btn_fill.isChecked()
    assert bar.btn_auto.isChecked()
    bar.close()
