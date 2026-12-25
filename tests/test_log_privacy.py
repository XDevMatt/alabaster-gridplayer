import logging
from pathlib import Path

from gridplayer.utils.log import log_environment
from gridplayer.utils.log_config import PrivacyFormatter


def test_debug_startup_omits_environment(monkeypatch, caplog):
    monkeypatch.setenv("PATH", "private-path-marker")
    monkeypatch.setenv("PRIVATE_TOKEN", "private-token-marker")
    with caplog.at_level(logging.DEBUG, logger="ENV"):
        log_environment()

    assert "Environment info" in caplog.text
    assert "private-path-marker" not in caplog.text
    assert "private-token-marker" not in caplog.text


def test_home_redacted_after_formatting(caplog):
    path = Path.home() / "movie.mp4"
    logging.getLogger("test").warning("Opening %s (%r)", path, str(path))
    line = PrivacyFormatter("%(message)s").format(caplog.records[-1])
    assert line.count("%USERPROFILE%") == 2
    assert str(Path.home()) not in line
