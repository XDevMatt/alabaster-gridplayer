import logging

from gridplayer.settings import Settings


def init_translator(app):
    """Alabaster ships English only, so no catalog is loaded.

    A leftover language code in settings.ini is ignored. Startup does not
    need any .qm file besides the English source strings.
    """

    log = logging.getLogger(__name__)

    lang = Settings().get("player/language")
    if lang != "en_US":
        log.debug("Ignoring unsupported UI language %s; using English", lang)
