"""Keep a cell from starting its next video while the context menu is open.

A cell that goes on to its next file makes a new video surface: a native
window of its own, with VLC's output window inside it. On Windows that new
window can take the activation from the menu, and a popup closes the moment
its window is no longer the active one, submenus and all. With a grid, one
cell or another is going on to its next file every few seconds, so the menu
closed under the pointer whenever any of them did.

So a cell that would start a load while the menu is open is held instead, one
hold per cell, and let go once it has closed. Nothing else changes while it
is open: the menu is built when opened and not touched after.
"""

import logging

from PyQt5.QtCore import QTimer

_log = logging.getLogger(__name__)

_open_menus = 0
# one per cell, in the order they came: what to call, by the cell
_held: dict[int, object] = {}


def is_menu_open() -> bool:
    return _open_menus > 0


def hold_while_menu_open(owner, func) -> bool:
    """True, and func held for when the menu has closed, if one is open;
    False where func is to be run now. Held again for the same owner, only
    the last is kept."""

    if not _open_menus:
        return False

    _held[id(owner)] = func

    return True


def menu_opened():
    global _open_menus

    _open_menus += 1


def menu_closed():
    global _open_menus

    _open_menus = max(0, _open_menus - 1)

    if not _open_menus and _held:
        # once the menu is fully gone, and what it was opened for has run
        QTimer.singleShot(0, _release_held)


def _release_held():
    if _open_menus:
        return

    held = list(_held.values())
    _held.clear()

    for func in held:
        try:
            func()
        except Exception:  # noqa: PERF203
            _log.exception("A load held while the menu was open failed")
