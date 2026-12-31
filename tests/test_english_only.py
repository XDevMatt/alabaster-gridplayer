"""Alabaster ships US English only: catalogs, language choice, and startup."""

from pathlib import Path

from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtWidgets import QApplication

from gridplayer.dialogs.settings import SettingsDialog
from gridplayer.main.init_translator import init_translator
from gridplayer.params.languages import LANGUAGES, get_system_language
from gridplayer.settings import Settings, default_value

ROOT = Path(__file__).resolve().parents[1]
SOURCE_TRANSLATIONS = ROOT / "resources" / "translations"
BUILT_TRANSLATIONS = ROOT / "gridplayer" / "resources" / "translations"


def test_only_us_english_source_catalog_is_kept():
    catalogs = sorted(path.name for path in SOURCE_TRANSLATIONS.glob("*.ts"))
    assert catalogs == ["en_US.ts"]


def test_no_compiled_catalogs_besides_english():
    if not BUILT_TRANSLATIONS.exists():
        return
    compiled = sorted(path.name for path in BUILT_TRANSLATIONS.glob("*.qm"))
    assert compiled in ([], ["en_US.qm"])


def test_language_choice_is_english_only():
    assert [language.code for language in LANGUAGES] == ["en_US"]
    assert get_system_language() == "en_US"
    assert default_value("player/language") == "en_US"


def test_startup_translator_ignores_a_missing_catalog():
    previous = Settings().get("player/language")
    Settings().set("player/language", "de_DE")
    try:
        app = QApplication.instance() or QApplication([])
        init_translator(app)
    finally:
        Settings().set("player/language", previous)


def test_language_page_offers_only_english():
    dialog = SettingsDialog(None)
    try:
        widget = dialog.widget("player/language")
        codes = [widget.item(row).data(Qt.UserRole) for row in range(widget.count())]
        assert codes == ["en_US"]
        assert dialog.value("player/language") == "en_US"
    finally:
        dialog.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def test_readme_has_no_crowdin_credits():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Crowdin" not in text
    assert "crowdin.com" not in text
    assert "vzhd1701" in text
    assert "GNU General Public License" in text
    assert "Upgrading from upstream GridPlayer" in text
    assert "GridPlayer-Alabaster" in text
    assert "Alabaster.exe" in text
    assert "portable_data" in text


def test_security_policy_points_at_github_advisories():
    text = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    assert "security/advisories" in text
    assert "0.2beta" in text
    assert "best effort" in text.lower()
