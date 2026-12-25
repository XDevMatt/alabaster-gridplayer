import logging
import multiprocessing
import platform

from PyQt5.QtCore import qVersion
from PyQt5.QtWidgets import QStyleFactory

from gridplayer.params import env
from gridplayer.utils.win32_dpi import log_dpi_awareness
from gridplayer.version import __display_name__, fork_version


def log_environment():
    log = logging.getLogger("ENV")

    log.info(f"{__display_name__} v.{fork_version()} starting")

    log_dpi_awareness(log)

    if log.getEffectiveLevel() != logging.DEBUG:
        return

    env_log = [
        "Environment info",
        "========",
        f"OS: {platform.platform()}",
        f"OS Ver: {platform.version()}",
        f"OS Release: {platform.release()}",
        f"Python: {platform.python_version()}",
        f"Qt: {qVersion()}",
        f"Qt platform: {env.QT_PLATFORM}" if env.QT_PLATFORM else "",
        f"MP Start method: {multiprocessing.get_start_method()}",
        f"is_pyinstaller_frozen: {env.IS_PYINSTALLER}",
        f"is_flatpak: {env.IS_FLATPAK}",
        f"is_snap: {env.IS_SNAP}",
        f"is_appimage: {env.IS_APPIMAGE}",
        f"QT Styles: {QStyleFactory.keys()}",
        "========",
    ]

    for e in filter(None, env_log):
        log.debug(e)
