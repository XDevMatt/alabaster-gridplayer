from PyQt5 import sip
from PyQt5.QtCore import pyqtSlot

from gridplayer.dialogs.about import AboutDialog
from gridplayer.dialogs.add_choice import show_failed
from gridplayer.dialogs.cell_settings import CellSettingsDialog
from gridplayer.dialogs.messagebox import QCustomMessageBox
from gridplayer.dialogs.missing_files import show_missing_files
from gridplayer.player.managers.base import ManagerBase
from gridplayer.utils.qt import translate


class DialogsManager(ManagerBase):
    @property
    def commands(self):
        return {
            "about": self.about,
            "cell_settings": self.cell_settings,
            "warning": self.warning,
        }

    def about(self):
        dialog = AboutDialog(self.parent())
        dialog.exec_()
        dialog.deleteLater()

    def cell_settings(self):
        """The cells are paused while the panel is open, and the ones that
        were playing play again after, whichever way it closed."""

        blocks = self._ctx.video_blocks.blocks_for_ids(
            self._ctx.commands.layout_order()
        )
        blocks = [b for b in blocks if b.video_params is not None]
        if not blocks:
            return

        playing = [b for b in blocks if not b.is_pause_wanted]
        for block in playing:
            block.set_pause(True)

        dialog = None
        try:
            dialog = CellSettingsDialog(blocks, self.parent())
            dialog.exec_()
        finally:
            if dialog is not None:
                dialog.deleteLater()
            for block in playing:
                if _is_gone(block):
                    continue
                block.set_pause(False)

    @pyqtSlot(str)
    def error(self, message):
        QCustomMessageBox.critical(self.parent(), translate("Dialog", "Error"), message)

    @pyqtSlot(str)
    def warning(self, message):
        QCustomMessageBox.warning(
            self.parent(), translate("Dialog", "Warning"), message
        )

    @pyqtSlot(object, bool)
    def failed(self, failed, is_nothing_added):
        show_failed(failed, is_nothing_added, self.parent())

    @pyqtSlot(list)
    def missing_files(self, paths):
        show_missing_files(paths, self.parent())


def _is_gone(block) -> bool:
    """A cell closed meanwhile, or closing: nothing to resume."""

    if isinstance(block, sip.simplewrapper) and sip.isdeleted(block):
        return True

    return block.video_params is None or block.is_closing
