"""A slim bar of everyday playback controls: discrete buttons, never sliders.

Shown from the menu or F7. Grid layout, Fit / Fill, rotate, and whether a
grid change is for this playlist or for Defaults.
"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from gridplayer.params.static import VideoCellViewMode
from gridplayer.params.theme import current_colors
from gridplayer.utils.qt import translate


def _button(text: str, tooltip: str = "") -> QPushButton:
    button = QPushButton(text)
    button.setFocusPolicy(Qt.NoFocus)
    button.setCursor(Qt.PointingHandCursor)
    button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
    button.setFixedHeight(24)
    if tooltip:
        button.setToolTip(tooltip)
    return button


class QuickBar(QWidget):
    hidden_by_user = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("QuickBar")
        self.setFixedHeight(32)
        self._all_cells = False
        self._writes_defaults = False

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(6, 3, 6, 3)
        self._layout.setSpacing(4)

        self._scope_label = QLabel()
        self._scope_label.setObjectName("QuickBarScope")

        self.btn_playlist = _button(
            translate("Quick Bar", "This Playlist"),
            translate(
                "Quick Bar",
                "Grid changes stay with this playlist.",
            ),
        )
        self.btn_defaults = _button(
            translate("Quick Bar", "Defaults"),
            translate(
                "Quick Bar",
                "Grid changes are saved as Defaults and applied here too.",
            ),
        )
        self.btn_use_defaults = _button(
            translate("Quick Bar", "Use Defaults"),
            translate(
                "Quick Bar",
                "Put the Defaults grid onto this playlist.",
            ),
        )

        self.btn_auto = _button(translate("Quick Bar", "Auto"))
        self.btn_3x1 = _button("3x1")
        self.btn_2x2 = _button("2x2")
        self.btn_1x1 = _button("1x1")
        self.btn_cols_minus = _button(translate("Quick Bar", "Cols -"))
        self.btn_cols_plus = _button(translate("Quick Bar", "Cols +"))
        self.btn_rows_minus = _button(translate("Quick Bar", "Rows -"))
        self.btn_rows_plus = _button(translate("Quick Bar", "Rows +"))

        self.btn_fit = _button(translate("View Mode", "Fit"))
        self.btn_fill = _button(translate("View Mode", "Fill"))
        self.btn_all = _button(
            translate("Quick Bar", "ALL"),
            translate("Quick Bar", "View and rotate apply to every cell."),
        )
        self.btn_rotate = _button(translate("Transform", "Rotate"))
        self.btn_auto_rotate = _button(
            translate("Quick Bar", "Auto-rotate"),
            translate("Transform", "Rotate Videos to Fit Cells"),
        )
        self.btn_hide = _button(translate("Quick Bar", "Hide"))

        for widget in (
            self._scope_label,
            self.btn_playlist,
            self.btn_defaults,
            self.btn_use_defaults,
            self._sep(),
            self.btn_auto,
            self.btn_3x1,
            self.btn_2x2,
            self.btn_1x1,
            self.btn_cols_minus,
            self.btn_cols_plus,
            self.btn_rows_minus,
            self.btn_rows_plus,
            self._sep(),
            self.btn_fit,
            self.btn_fill,
            self.btn_all,
            self.btn_rotate,
            self.btn_auto_rotate,
        ):
            self._layout.addWidget(widget)

        self._layout.addStretch(1)
        self._layout.addWidget(self.btn_hide)

        self.btn_hide.clicked.connect(self.hidden_by_user.emit)
        self.btn_playlist.clicked.connect(lambda: self.set_writes_defaults(False))
        self.btn_defaults.clicked.connect(lambda: self.set_writes_defaults(True))
        self.btn_all.clicked.connect(self._toggle_all)

        self._apply_style()
        self.refresh_scope()

    def _sep(self) -> QLabel:
        sep = QLabel("·")
        sep.setAlignment(Qt.AlignCenter)
        return sep

    def _apply_style(self):
        colors = current_colors()
        self.setStyleSheet(
            f"""
            QWidget#QuickBar {{
                background-color: {colors["window"]};
                border-bottom: 1px solid {colors["border"]};
            }}
            QPushButton {{
                background-color: {colors["button"]};
                color: {colors["button_text"]};
                border: 1px solid {colors["border"]};
                padding: 1px 7px;
            }}
            QPushButton:checked {{
                background-color: {colors["highlight"]};
                color: {colors["highlighted_text"]};
            }}
            QLabel {{
                color: {colors["text"]};
            }}
            """
        )
        for button in self.findChildren(QPushButton):
            button.setCheckable(
                button
                in (
                    self.btn_playlist,
                    self.btn_defaults,
                    self.btn_auto,
                    self.btn_3x1,
                    self.btn_2x2,
                    self.btn_1x1,
                    self.btn_fit,
                    self.btn_fill,
                    self.btn_all,
                    self.btn_auto_rotate,
                )
            )

    @property
    def all_cells(self) -> bool:
        return self._all_cells

    @property
    def writes_defaults(self) -> bool:
        return self._writes_defaults

    def set_writes_defaults(self, writes_defaults: bool):
        self._writes_defaults = writes_defaults
        self.refresh_scope()

    def _toggle_all(self):
        self._all_cells = not self._all_cells
        self.btn_all.setChecked(self._all_cells)

    def refresh_scope(self):
        self.btn_playlist.setChecked(not self._writes_defaults)
        self.btn_defaults.setChecked(self._writes_defaults)
        if self._writes_defaults:
            self._scope_label.setText(translate("Quick Bar", "Grid → Defaults"))
        else:
            self._scope_label.setText(translate("Quick Bar", "Grid → Playlist"))

    def refresh_from_player(self, commands, active_block):
        """Keep the checked buttons in step with the grid and the active cell."""

        try:
            is_fixed = commands.is_grid_fixed()
            cols = commands.grid_cols()
            rows = commands.grid_rows()
        except (AttributeError, KeyError):
            is_fixed, cols, rows = False, 0, 0

        self.btn_auto.setChecked(not is_fixed)
        self.btn_3x1.setChecked(is_fixed and cols == 3 and rows == 1)
        self.btn_2x2.setChecked(is_fixed and cols == 2 and rows == 2)
        self.btn_1x1.setChecked(is_fixed and cols == 1 and rows == 1)

        mode = None
        if active_block is not None and active_block.video_params is not None:
            mode = active_block.video_params.cell_view_mode
        self.btn_fit.setChecked(mode == VideoCellViewMode.FIT)
        self.btn_fill.setChecked(mode == VideoCellViewMode.FILL)

        try:
            self.btn_auto_rotate.setChecked(bool(commands.is_auto_rotate()))
        except (AttributeError, KeyError):
            self.btn_auto_rotate.setChecked(False)

        self.btn_all.setChecked(self._all_cells)
        self.refresh_scope()
