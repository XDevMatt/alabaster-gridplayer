"""The Cell Settings panel: every cell's per-cell options in one table.

One column per cell and an [ALL] column in front. A value picked in [ALL]
is staged for every cell the row applies to; a value picked under a cell is
staged for that cell. Nothing reaches the cells until OK or Apply, and then
only what differs, through the cells' own setters (utils/cell_settings.py).
The player pauses the cells while this is open and puts them back after.
"""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QFont
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QLabel,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from gridplayer.utils.cell_settings import KEEP, CellSettingsModel
from gridplayer.utils.qt import translate

_COLUMN_WIDTH = 150
_ALL_COLUMN = 0


class _ChoiceEditor(QComboBox):
    """A drop-down. Where the value is none of the choices (cells that
    differ, in [ALL]; or a setting the choices do not name) a first item
    says so, and goes once something is picked."""

    picked = pyqtSignal(object)

    def __init__(self, choices, placeholder, parent=None):
        super().__init__(parent)

        self._placeholder = placeholder
        self._has_placeholder = False
        self.setFocusPolicy(Qt.StrongFocus)

        for title, value in choices:
            self.addItem(title, value)

        self.activated.connect(self._on_activated)

    def _data_index(self, value):
        start = 1 if self._has_placeholder else 0
        for idx in range(start, self.count()):
            if self.itemData(idx) == value:
                return idx
        return -1

    def set_value(self, value):
        self.blockSignals(True)
        try:
            idx = -1 if value is KEEP else self._data_index(value)

            if idx < 0:
                if not self._has_placeholder:
                    self.insertItem(0, self._placeholder, KEEP)
                    self._has_placeholder = True
                self.setCurrentIndex(0)
            else:
                if self._has_placeholder:
                    self.removeItem(0)
                    self._has_placeholder = False
                    idx -= 1
                self.setCurrentIndex(idx)
        finally:
            self.blockSignals(False)

    def _on_activated(self, idx):
        value = self.itemData(idx)
        if value is KEEP:
            return

        if self._has_placeholder:
            self.blockSignals(True)
            self.removeItem(0)
            self._has_placeholder = False
            self.setCurrentIndex(idx - 1)
            self.blockSignals(False)

        self.picked.emit(value)


class _NumberEditor:
    """A spin box. In [ALL] it has one step below its lowest value, which
    reads as the placeholder: there the cells differ."""

    @staticmethod
    def make(row, with_placeholder, placeholder, parent=None):
        if row.kind == "int":
            box = QSpinBox(parent)
            low, high, step = int(row.lo), int(row.hi), int(row.step)
        else:
            box = QDoubleSpinBox(parent)
            box.setDecimals(row.decimals)
            low, high, step = row.lo, row.hi, row.step

        floor = low - step if with_placeholder else low
        box.setRange(floor, high)
        box.setSingleStep(step)
        box.setSuffix(row.suffix)
        box.setKeyboardTracking(False)
        box.setFocusPolicy(Qt.StrongFocus)
        if with_placeholder:
            box.setSpecialValueText(placeholder)

        box.set_value = lambda value, b=box: _set_number(b, value)
        return box


def _set_number(box, value):
    box.blockSignals(True)
    try:
        box.setValue(box.minimum() if value is KEEP else value)
    finally:
        box.blockSignals(False)


class CellSettingsDialog(QDialog):
    def __init__(self, blocks, parent=None):
        super().__init__(parent)

        self.model = CellSettingsModel(blocks)

        self.setWindowTitle(translate("Cell Settings", "Cell Settings"))
        self.setModal(True)

        self._mixed = translate("Cell Settings", "(mixed)")
        self._other = translate("Cell Settings", "(other)")

        # key -> {column: editor}; [ALL] is column 0, cell i is column i + 1
        self.editors: dict[str, dict[int, object]] = {}
        self._table_row: dict[str, int] = {}

        self._build()

    def _build(self):
        hint = QLabel(
            translate(
                "Cell Settings",
                "Playback is paused while this is open. Picking a value under "
                "[ALL] sets it for every cell it applies to. Nothing changes "
                "until OK or Apply.",
            ),
            self,
        )
        hint.setWordWrap(True)

        self.table = QTableWidget(self)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(False)
        self.table.verticalHeader().setVisible(False)

        n_cells = len(self.model.blocks)
        self.table.setColumnCount(n_cells + 2)
        self.table.setHorizontalHeaderLabels(
            ["", translate("Actions", "[ALL]")]
            + [self._cell_title(i, b) for i, b in enumerate(self.model.blocks)]
        )
        self.table.setColumnWidth(0, 170)
        for col in range(1, n_cells + 2):
            self.table.setColumnWidth(col, _COLUMN_WIDTH)
        for i, block in enumerate(self.model.blocks):
            header = self.table.horizontalHeaderItem(i + 2)
            header.setToolTip(self._cell_tooltip(block))

        group = None
        for row in self.model.rows:
            if not any(self.model.applies(i, row.key) for i in range(n_cells)):
                continue

            if row.group != group:
                group = row.group
                self._add_group_row(group, n_cells)

            self._add_row(row, n_cells)

        self.table.resizeRowsToContents()
        self.table.horizontalHeader().setStretchLastSection(False)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Apply | QDialogButtonBox.Cancel,
            Qt.Horizontal,
            self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.Apply).clicked.connect(self.apply)
        self.buttons = buttons

        root = QVBoxLayout(self)
        root.addWidget(hint)
        root.addWidget(self.table, 1)
        root.addWidget(buttons)

        width = min(170 + _COLUMN_WIDTH * (n_cells + 1) + 60, 1400)
        self.resize(max(width, 600), 640)

    @staticmethod
    def _cell_title(idx, block):
        name = block.video_params.cell_title() if block.video_params else ""
        name = name.replace("\\", "/").rsplit("/", 1)[-1]
        if len(name) > 16:
            name = name[:15] + "…"
        return f"{idx + 1}\n{name}"

    @staticmethod
    def _cell_tooltip(block):
        if block.video_params is None:
            return ""
        return block.video_params.cell_title(full_path=True)

    def _add_group_row(self, title, n_cells):
        row_idx = self.table.rowCount()
        self.table.insertRow(row_idx)

        item = QTableWidgetItem(title)
        font = QFont(item.font())
        font.setBold(True)
        item.setFont(font)
        item.setBackground(QBrush(self.palette().alternateBase()))
        item.setFlags(Qt.ItemIsEnabled)
        self.table.setItem(row_idx, 0, item)
        self.table.setSpan(row_idx, 0, 1, n_cells + 2)

    def _add_row(self, row, n_cells):
        row_idx = self.table.rowCount()
        self.table.insertRow(row_idx)
        self._table_row[row.key] = row_idx

        label = QTableWidgetItem(row.label)
        label.setFlags(Qt.ItemIsEnabled)
        self.table.setItem(row_idx, 0, label)

        editors = {}

        all_editor = self._make_editor(row, with_placeholder=True)
        self._connect(all_editor, lambda v, k=row.key: self._on_all(k, v))
        self.table.setCellWidget(row_idx, 1, all_editor)
        editors[_ALL_COLUMN] = all_editor

        for i in range(n_cells):
            col = i + 1
            if not self.model.applies(i, row.key):
                dash = QLabel("—", self)
                dash.setAlignment(Qt.AlignCenter)
                dash.setEnabled(False)
                self.table.setCellWidget(row_idx, col + 1, dash)
                continue

            editor = self._make_editor(row, with_placeholder=False)
            self._connect(editor, lambda v, k=row.key, c=i: self._on_cell(k, c, v))
            self.table.setCellWidget(row_idx, col + 1, editor)
            editors[col] = editor

        self.editors[row.key] = editors
        self._refresh_row(row.key)

    def _make_editor(self, row, *, with_placeholder):
        if row.kind == "choice":
            placeholder = self._mixed if with_placeholder else self._other
            return _ChoiceEditor(row.choices, placeholder, self)

        return _NumberEditor.make(row, with_placeholder, self._mixed, self)

    @staticmethod
    def _connect(editor, slot):
        if isinstance(editor, _ChoiceEditor):
            editor.picked.connect(slot)
        else:
            editor.valueChanged.connect(slot)

    def _on_cell(self, key, cell_idx, value):
        self.model.set_cell(cell_idx, key, value)
        self._refresh_row(key)

    def _on_all(self, key, value):
        if value is KEEP:
            return
        # the one step under the lowest is the placeholder, not a value
        row = next(r for r in self.model.rows if r.key == key)
        if row.kind != "choice" and value < row.lo:
            return

        self.model.set_all(key, value)
        self._refresh_row(key)

    def _refresh_row(self, key):
        """Show what is staged: each cell's value, and [ALL]'s as the one
        every cell has, or mixed."""

        editors = self.editors[key]
        for col, editor in editors.items():
            if col == _ALL_COLUMN:
                editor.set_value(self.model.all_value(key))
            else:
                editor.set_value(self.model.value(col - 1, key))

    def apply(self):
        self.model.apply()
        for key in self.editors:
            self._refresh_row(key)

    def accept(self):
        self.apply()
        super().accept()
