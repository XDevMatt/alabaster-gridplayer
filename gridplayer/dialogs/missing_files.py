"""One summary of the media files a playlist named that are not there.

The list scrolls when it is long, says how many there are, and can be
copied. Closing it leaves the files that were found playing.
"""

from pathlib import Path

from PyQt5.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from gridplayer.utils.qt import count_txt, translate

# how tall the list is before it scrolls
LIST_MIN_HEIGHT_PX = 160
LIST_MAX_HEIGHT_PX = 320


class MissingFilesDialog(QDialog):
    def __init__(self, paths: list[Path], parent=None):
        super().__init__(parent)

        self._paths = list(paths)
        self._copy_text = "\n".join(str(path) for path in self._paths)

        self.setWindowTitle(translate("Dialog - Missing files", "Missing files"))
        self.setModal(True)

        count = len(self._paths)
        if count == 1:
            heading = translate("Dialog - Missing files", "1 file was not found")
        else:
            heading = translate(
                "Dialog - Missing files", "{COUNT} files were not found"
            ).format(COUNT=count_txt(count))

        title = QLabel(heading)
        title.setWordWrap(True)
        font = title.font()
        font.setBold(True)
        title.setFont(font)

        info = QLabel(
            translate(
                "Dialog - Missing files",
                "The files that were found will keep playing. Paths are"
                " shown as the playlist saved them.",
            )
        )
        info.setWordWrap(True)

        self._list = QPlainTextEdit()
        self._list.setReadOnly(True)
        self._list.setPlainText(self._copy_text)
        self._list.setMinimumHeight(LIST_MIN_HEIGHT_PX)
        self._list.setMaximumHeight(LIST_MAX_HEIGHT_PX)
        self._list.setLineWrapMode(QPlainTextEdit.NoWrap)

        copy_button = QPushButton(translate("Dialog", "Copy"))
        copy_button.setAutoDefault(False)
        copy_button.clicked.connect(self._copy)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok)
        buttons.accepted.connect(self.accept)

        bottom = QHBoxLayout()
        bottom.addWidget(copy_button)
        bottom.addStretch(1)
        bottom.addWidget(buttons)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(info)
        layout.addWidget(self._list, 1)
        layout.addLayout(bottom)

        self.resize(560, 360)

    def listed_text(self) -> str:
        return self._list.toPlainText()

    def _copy(self) -> None:
        QApplication.clipboard().setText(self._copy_text)


def show_missing_files(paths: list[Path], parent=None) -> None:
    if not paths:
        return

    dialog = MissingFilesDialog(paths, parent)
    dialog.exec_()
    dialog.deleteLater()
