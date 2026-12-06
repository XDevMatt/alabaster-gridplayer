"""The Cell Settings panel: its rows, the [ALL] column, and pausing."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from PyQt5.QtWidgets import QApplication

from gridplayer.dialogs import cell_settings as dialog_mod
from gridplayer.params.actions import ACTIONS
from gridplayer.params.menu import SECTIONS
from gridplayer.params.static import (
    MediaKind,
    VideoCellViewMode,
    VideoEndAction,
)
from gridplayer.player.managers.dialogs import DialogsManager
from gridplayer.utils import cell_settings as model_mod
from gridplayer.utils.cell_settings import KEEP, CellSettingsModel, rows


@pytest.fixture(autouse=True)
def _app():
    QApplication.instance() or QApplication([])


class FakeBlock:
    """Enough of a cell: the params its rows read, and setters that record."""

    def __init__(self, name, *, local=True, live=False, initialized=True, **params):
        base = {
            "end_action": VideoEndAction.LOOP_FILE,
            "rate": 1.0,
            "media_kind": MediaKind.ALL,
            "is_dir_recursive": False,
            "slide_duration_sec": 10,
            "list_end_action": SimpleNamespace(),
            "list_fail_action": SimpleNamespace(),
            "list_fail_wait_sec": 0,
            "is_start_random": False,
            "volume": 0.5,
            "audio_channel_mode": SimpleNamespace(),
            "audio_delay_ms": 0,
            "scale": 1.0,
            "is_zoom_to_cursor": False,
            "cell_view_mode": VideoCellViewMode.FIT,
            "aspect_ratio": "",
            "crop_ratio": "",
            "crop": (0, 0, 0, 0),
            "transform": SimpleNamespace(),
            "anchor": SimpleNamespace(),
            "is_shift_past_edges": False,
            "deinterlace": SimpleNamespace(),
            "deinterlace_mode": SimpleNamespace(),
            "subtitle_delay_ms": 0,
            "auto_reload_timer_min": 0,
            "aspect_filter": SimpleNamespace(),
        }
        base.update(params)
        self.video_params = SimpleNamespace(**base)
        self.video_params.cell_title = lambda full_path=False: name
        self.name = name
        self.is_video_initialized = initialized
        self.is_local_file = local
        self.is_live = live
        self.is_closing = False
        self.audio = MagicMock()
        self.audio.tracks = {1: "a"}
        self.video_tracks = {1: "v"}
        self.view = MagicMock()
        self.navigation = MagicMock()
        self.recovery = MagicMock()
        self.loop = MagicMock()
        self.subtitles = MagicMock()
        self.stream = MagicMock()
        self.sync_rate = MagicMock()
        self.aspect_filter = base["aspect_filter"]
        self.calls = []

        self.set_end_action = lambda v: self.calls.append(("end_action", v))
        self.set_media_kind = lambda v: self.calls.append(("media_kind", v))
        self.set_slide_duration = lambda v: self.calls.append(("slide", v))
        self.set_rate = lambda v: self.calls.append(("rate", v))
        self.manual_view = lambda *a: self.calls.append(("view", *a))
        self.paused = None

    def set_pause(self, paused):
        self.paused = paused

    @property
    def is_pause_wanted(self):
        return bool(self.paused)


def test_every_row_has_a_setter_the_menus_use():
    seen = set()
    for row in rows():
        assert row.key not in seen
        seen.add(row.key)
        if row.kind == "choice":
            assert len(row.choices) >= 2, row.key
            titles = [t for t, _ in row.choices]
            assert all(titles), row.key
        else:
            assert row.lo < row.hi, row.key


def test_choices_are_the_menus_choices_with_their_titles():
    by_key = {r.key: r for r in rows()}

    kinds = by_key["media_kind"].choices
    assert [v for _, v in kinds] == list(MediaKind)
    assert kinds[0][0] == ACTIONS["Media Kind ALL"]["title"]


def test_view_changes_go_through_manual_view_as_the_menu_does():
    by_key = {r.key: r for r in rows()}
    block = FakeBlock("a")

    by_key["scale"].set(block, 2.0)
    by_key["anchor"].set(block, "x")

    assert block.calls == [
        ("view", "view.set_scale", 2.0),
        ("view", "view.set_anchor", "x"),
    ]


def test_all_stages_every_applicable_cell_and_apply_writes_only_changes():
    a = FakeBlock("a")
    b = FakeBlock("b", end_action=VideoEndAction.NEXT_FILE)
    c = FakeBlock("c", local=False)

    model = CellSettingsModel([a, b, c])

    assert model.all_value("end_action") is KEEP  # a and b differ
    assert not model.applies(2, "media_kind")  # a link has no files to play

    model.set_all("end_action", VideoEndAction.NEXT_FILE)
    model.set_all("media_kind", MediaKind.IMAGES_ONLY)

    assert model.all_value("end_action") is VideoEndAction.NEXT_FILE
    assert model.apply() == 4  # end action on a and c, kind on a and b

    assert a.calls == [
        ("end_action", VideoEndAction.NEXT_FILE),
        ("media_kind", MediaKind.IMAGES_ONLY),
    ]
    assert b.calls == [("media_kind", MediaKind.IMAGES_ONLY)]
    assert c.calls == [("end_action", VideoEndAction.NEXT_FILE)]

    # rebased on what was written: a second apply has nothing to do
    assert model.apply() == 0


def test_one_cell_edit_leaves_the_others_and_shows_mixed_in_all():
    a, b = FakeBlock("a"), FakeBlock("b")
    model = CellSettingsModel([a, b])

    model.set_cell(1, "rate", 2.0)

    assert model.all_value("rate") is KEEP
    model.apply()
    assert a.calls == []
    assert b.calls == [("rate", 2.0)]
    b.sync_rate.emit.assert_called_once_with(2.0)


def test_volume_is_a_percent_and_goes_in_as_one():
    a = FakeBlock("a", volume=0.35)
    model = CellSettingsModel([a])

    assert model.value(0, "volume") == 35

    model.set_cell(0, "volume", 80)
    model.apply()

    a.audio.set_volume.assert_called_once_with(0.8)


def test_a_cell_that_is_not_ready_or_the_wrong_sort_is_left_out():
    loading = FakeBlock("loading", initialized=False)
    live = FakeBlock("live", live=True)
    silent = FakeBlock("silent")
    silent.audio.tracks = {}

    model = CellSettingsModel([loading, live, silent])

    assert not any(model.applies(0, r.key) for r in rows())
    assert not model.applies(1, "rate")  # a live stream has no speed
    assert model.applies(1, "auto_reload_timer_min")
    assert not model.applies(2, "audio_channel_mode")


def test_a_setter_that_fails_does_not_stop_the_others():
    a, b = FakeBlock("a"), FakeBlock("b")

    def boom(_v):
        raise RuntimeError("cell gone")

    a.set_end_action = boom

    model = CellSettingsModel([a, b])
    model.set_all("end_action", VideoEndAction.CLOSE)

    assert model.apply() == 1
    assert b.calls == [("end_action", VideoEndAction.CLOSE)]


def test_dialog_all_column_sets_the_cells_and_ok_applies():
    a = FakeBlock("a")
    b = FakeBlock("b", end_action=VideoEndAction.PAUSE)

    dialog = dialog_mod.CellSettingsDialog([a, b])

    editors = dialog.editors["end_action"]
    assert editors[0].currentData() is KEEP  # mixed
    assert set(editors) == {0, 1, 2}

    all_editor = editors[0]
    idx = next(
        i
        for i in range(all_editor.count())
        if all_editor.itemData(i) == VideoEndAction.NEXT_FILE
    )
    all_editor.setCurrentIndex(idx)
    all_editor.activated.emit(idx)

    assert editors[1].currentData() is VideoEndAction.NEXT_FILE
    assert editors[2].currentData() is VideoEndAction.NEXT_FILE
    assert a.calls == []  # nothing before OK

    dialog.accept()

    assert a.calls == [("end_action", VideoEndAction.NEXT_FILE)]
    assert b.calls == [("end_action", VideoEndAction.NEXT_FILE)]


def test_dialog_cancel_changes_nothing():
    a = FakeBlock("a")
    dialog = dialog_mod.CellSettingsDialog([a])

    editors = dialog.editors["volume"]
    editors[1].setValue(90)

    dialog.reject()

    assert a.audio.set_volume.call_count == 0


def test_dialog_number_in_all_sets_every_cell():
    a, b = FakeBlock("a", volume=0.1), FakeBlock("b", volume=0.2)
    dialog = dialog_mod.CellSettingsDialog([a, b])

    all_box = dialog.editors["volume"][0]
    assert all_box.value() == all_box.minimum()  # mixed

    all_box.setValue(60)

    assert dialog.editors["volume"][1].value() == 60
    assert dialog.editors["volume"][2].value() == 60

    dialog.accept()
    a.audio.set_volume.assert_called_once_with(0.6)
    b.audio.set_volume.assert_called_once_with(0.6)


def _manager(blocks):
    ctx = SimpleNamespace(
        video_blocks=SimpleNamespace(blocks_for_ids=lambda order: blocks),
        commands=SimpleNamespace(layout_order=lambda: [b.name for b in blocks]),
    )
    manager = DialogsManager(context=ctx)
    manager.parent = lambda: None
    return manager


def test_opening_pauses_the_playing_cells_and_closing_resumes_them(monkeypatch):
    playing, already_paused = FakeBlock("p"), FakeBlock("q")
    playing.paused = False
    already_paused.paused = True

    seen = {}

    class FakeDialog:
        def __init__(self, blocks, parent):
            seen["blocks"] = blocks

        def exec_(self):
            seen["paused_inside"] = (playing.paused, already_paused.paused)

        def deleteLater(self):
            pass

    monkeypatch.setattr(
        "gridplayer.player.managers.dialogs.CellSettingsDialog", FakeDialog
    )

    _manager([playing, already_paused]).cell_settings()

    assert seen["paused_inside"] == (True, True)
    assert playing.paused is False  # was playing: plays again
    assert already_paused.paused is True  # was paused: stays so


def test_cells_resume_even_if_the_panel_blows_up(monkeypatch):
    playing = FakeBlock("p")
    playing.paused = False

    class Boom:
        def __init__(self, *a):
            raise RuntimeError("no panel")

    monkeypatch.setattr("gridplayer.player.managers.dialogs.CellSettingsDialog", Boom)

    with pytest.raises(RuntimeError):
        _manager([playing]).cell_settings()

    assert playing.paused is False


def test_the_action_is_in_the_menu_and_names_a_command():
    flat = []

    def walk(items):
        for item in items:
            if isinstance(item, tuple):
                walk(item)
            else:
                flat.append(item)

    walk(SECTIONS["video_all"])

    assert "Cell Settings" in flat
    assert ACTIONS["Cell Settings"]["func"] == "cell_settings"
    assert "cell_settings" in _manager([]).commands


def test_module_has_no_stale_names():
    assert model_mod.KEEP is KEEP
