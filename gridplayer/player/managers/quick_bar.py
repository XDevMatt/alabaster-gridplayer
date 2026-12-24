from PyQt5.QtCore import QEvent
from PyQt5.QtWidgets import QVBoxLayout, QWidget

from gridplayer.params.static import VideoCellViewMode
from gridplayer.player.managers.base import ManagerBase
from gridplayer.settings import Settings
from gridplayer.widgets.quick_bar import QuickBar


class QuickBarManager(ManagerBase):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        parent = self.parent()
        self._ctx.grid_writes_defaults = False
        self._ctx.is_quick_bar_shown = Settings().get("player/show_quick_bar")

        layout = QVBoxLayout(parent)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._bar = QuickBar(parent)
        self._host = QWidget(parent)
        self._ctx.grid_host = self._host

        layout.addWidget(self._bar)
        layout.addWidget(self._host, 1)

        self._bar.hidden_by_user.connect(self.hide_quick_bar)
        self._bar.btn_use_defaults.clicked.connect(self._use_defaults)
        self._bar.btn_auto.clicked.connect(self._auto)
        self._bar.btn_3x1.clicked.connect(lambda: self._preset(3, 1))
        self._bar.btn_2x2.clicked.connect(lambda: self._preset(2, 2))
        self._bar.btn_1x1.clicked.connect(lambda: self._preset(1, 1))
        self._bar.btn_cols_minus.clicked.connect(lambda: self._nudge_cols(-1))
        self._bar.btn_cols_plus.clicked.connect(lambda: self._nudge_cols(1))
        self._bar.btn_rows_minus.clicked.connect(lambda: self._nudge_rows(-1))
        self._bar.btn_rows_plus.clicked.connect(lambda: self._nudge_rows(1))
        self._bar.btn_fit.clicked.connect(lambda: self._view(VideoCellViewMode.FIT))
        self._bar.btn_fill.clicked.connect(lambda: self._view(VideoCellViewMode.FILL))
        self._bar.btn_rotate.clicked.connect(self._rotate)
        self._bar.btn_auto_rotate.clicked.connect(self._auto_rotate)
        self._bar.btn_playlist.clicked.connect(self._scope_changed)
        self._bar.btn_defaults.clicked.connect(self._scope_changed)

        self._apply_visibility()

    @property
    def commands(self):
        return {
            "toggle_quick_bar": self.toggle_quick_bar,
            "is_quick_bar_shown": lambda: self._ctx.is_quick_bar_shown,
            "show_quick_bar": self.show_quick_bar,
            "hide_quick_bar": self.hide_quick_bar,
        }

    @property
    def event_map(self):
        return {QEvent.WindowStateChange: self._on_window_state}

    def _on_window_state(self, event):
        self._apply_visibility()
        return False

    def init(self):
        self.refresh()

    def toggle_quick_bar(self):
        if self._ctx.is_quick_bar_shown:
            self.hide_quick_bar()
        else:
            self.show_quick_bar()

    def set_shown(self, is_shown: bool):
        if is_shown:
            self.show_quick_bar()
        else:
            self.hide_quick_bar()

    def show_quick_bar(self):
        self._ctx.is_quick_bar_shown = True
        Settings().set("player/show_quick_bar", True)
        self._apply_visibility()
        self.refresh()

    def hide_quick_bar(self):
        self._ctx.is_quick_bar_shown = False
        Settings().set("player/show_quick_bar", False)
        self._apply_visibility()

    def on_fullscreen_changed(self):
        self._apply_visibility()

    def refresh(self, *_):
        if not self._ctx.is_quick_bar_shown:
            return
        self._bar.refresh_from_player(
            self._ctx.commands, getattr(self._ctx, "active_block", None)
        )

    def _apply_visibility(self):
        fullscreen = False
        parent = self.parent()
        if parent is not None:
            fullscreen = bool(parent.isFullScreen())
        self._bar.setVisible(self._ctx.is_quick_bar_shown and not fullscreen)

    def _scope_changed(self):
        self._ctx.grid_writes_defaults = self._bar.writes_defaults
        self.refresh()

    def _use_defaults(self):
        self._ctx.commands.apply_grid_defaults_here()
        self.refresh()

    def _auto(self):
        self._ctx.commands.set_grid_auto()
        self.refresh()

    def _preset(self, cols, rows):
        self._ctx.commands.apply_grid_preset(cols, rows)
        self.refresh()

    def _nudge_cols(self, delta):
        self._ctx.commands.nudge_grid_cols(delta)
        self.refresh()

    def _nudge_rows(self, delta):
        self._ctx.commands.nudge_grid_rows(delta)
        self.refresh()

    def _view(self, mode: VideoCellViewMode):
        if self._bar.all_cells:
            self._ctx.commands.all("set_cell_view_mode", mode)
        else:
            active = getattr(self._ctx, "active_block", None)
            if active is not None:
                active.view.apply_cell_view_mode(mode)
        self.refresh()

    def _rotate(self):
        if self._bar.all_cells:
            self._ctx.commands.all_rotate_step()
        else:
            active = getattr(self._ctx, "active_block", None)
            if active is not None:
                active.rotate_step()
        self.refresh()

    def _auto_rotate(self):
        self._ctx.commands.toggle_auto_rotate()
        self.refresh()
