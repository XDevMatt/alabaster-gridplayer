"""View Mode and Rotate sit on the cell menu and on [ALL], not under Video."""

from gridplayer.params.actions import ACTIONS
from gridplayer.params.menu import SECTIONS


def _names(items):
    return [item[0] if isinstance(item, tuple) else item for item in items]


def _submenu(items, name):
    return next(item for item in items if isinstance(item, tuple) and item[0] == name)


def test_the_cell_menu_puts_view_mode_and_rotate_up_front():
    names = _names(SECTIONS["video_active"])
    at = names.index("Next Video")

    assert names[at + 1 : at + 6] == [
        "---",
        "View Mode",
        "Rotate",
        "Transform",
        "---",
    ]
    assert _submenu(SECTIONS["video_active"], "View Mode")[1:] == (
        "View Mode Fill",
        "View Mode Fit",
        "View Mode Stretch",
    )
    assert "View Mode" not in _names(_submenu(SECTIONS["video_active"], "Video"))
    assert "Transform" not in _names(_submenu(SECTIONS["video_active"], "Video"))


def test_the_all_menu_puts_view_mode_and_rotate_up_front():
    everything = _submenu(SECTIONS["video_all"], "[ALL]")
    names = _names(everything)
    at = names.index("Stop [ALL]")

    assert names[at + 1 : at + 6] == [
        "---",
        "View Mode",
        "Rotate [ALL]",
        "Transform",
        "---",
    ]
    assert _submenu(everything, "View Mode")[1:] == (
        "View Mode Fill [ALL]",
        "View Mode Fit [ALL]",
        "View Mode Stretch [ALL]",
    )
    assert "View Mode" not in _names(_submenu(everything, "Video"))
    assert "Transform" not in _names(_submenu(everything, "Video"))


def test_rotate_and_fit_fill_have_keys():
    assert ACTIONS["View Mode Fit / Fill"]["keys"] == ["Double Click", "W"]
    assert ACTIONS["Rotate"]["key"] == "V"
    assert ACTIONS["View Mode Fit / Fill [ALL]"]["key"] == "Shift+W"
    assert ACTIONS["Rotate [ALL]"]["key"] == "Shift+V"
