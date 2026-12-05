from pathlib import Path

from gridplayer.version import __app_name__, __exe_name__

ROOT = Path(__file__).parent.parent


def test_the_program_file_is_not_upstreams():
    assert __exe_name__ == "Alabaster"
    assert __exe_name__.lower() != __app_name__.lower()


def test_file_associations_run_the_alabaster_exe():
    from scripts.windows import generate_file_associations as gen

    block = gen.generate_ext_block("mp4", "Video", True, True)

    assert r"{app}\Alabaster.exe" in block
    assert "GridPlayer.exe" not in block
    assert "GridPlayer.exe" not in gen.generate_client_block()


def test_the_installer_and_portable_build_use_the_exe_name():
    iss = (ROOT / "scripts/windows/installer.iss").read_text()
    portable = (ROOT / "scripts/windows/build_portable.py").read_text()

    assert "{APP_NAME}.exe" not in iss
    assert "{APP_EXE_NAME}.exe" in iss
    assert '"APP_EXE_NAME": exe_name' in portable
    assert 'f"{exe_name}.exe"' in portable


def test_the_docs_do_not_send_anyone_to_upstreams_exe():
    for name in ("README.md", "docs/install.md", "docs/quick-start.md", "docs/faq.md"):
        assert "GridPlayer.exe" not in (ROOT / name).read_text(), name
