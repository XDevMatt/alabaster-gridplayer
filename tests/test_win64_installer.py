"""The Win64 installer is per-user, optional about associations, and stamped."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from gridplayer.build_info import reported_version, version_from_build_json
from gridplayer.utils.frozen_stdio import use_frozen_stdout
from gridplayer.version import __fork_version__

ROOT = Path(__file__).resolve().parents[1]


def _load(name, filename):
    path = ROOT / "scripts" / "windows" / filename
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def identity():
    return _load("build_identity", "build_identity.py")


@pytest.fixture(scope="module")
def installer():
    return _load("build_installer", "build_installer.py")


@pytest.fixture(scope="module")
def associations():
    return _load("generate_file_associations", "generate_file_associations.py")


def test_fork_version_is_what_the_stamp_records(identity):
    assert identity.fork_version() == __fork_version__
    numeric = identity.numeric_version(__fork_version__)
    assert numeric.count(".") == 3
    assert all(part.isdigit() for part in numeric.split("."))


def test_numeric_version_examples(identity):
    assert identity.numeric_version("0.2beta_rc1") == "0.2.0.0"
    assert identity.numeric_version("0.5.5") == "0.5.5.0"


def test_write_identity_records_version_and_commit(identity, tmp_path, monkeypatch):
    monkeypatch.setattr(identity, "git_commit", lambda: "a" * 40)
    path = tmp_path / "BUILD.json"
    record = identity.write_identity(path, commit="a" * 40)
    text = path.read_text(encoding="utf-8")
    assert record["version"] == __fork_version__
    assert record["source_commit"] == "a" * 40
    assert json.loads(text)["version"] == __fork_version__
    assert "@" not in text
    assert "Users" not in text
    assert "\\" not in text


def test_shipped_record_keeps_the_stamp(identity):
    stamp = identity.identity_record(version="0.2beta_rc1", commit="b" * 40)
    shipped = identity.shipped_build_record(
        stamp,
        python="3.10.0",
        packages=[{"name": "yt-dlp", "version": "2026.7.4"}],
    )
    assert shipped["version"] == "0.2beta_rc1"
    assert shipped["source_commit"] == "b" * 40
    assert shipped["packages"] == [{"name": "yt-dlp", "version": "2026.7.4"}]


def test_sha256_file_matches_the_bytes(tmp_path):
    portable = _load("build_portable", "build_portable.py")
    path = tmp_path / "blob.bin"
    payload = b"abc" * 10000
    path.write_bytes(payload)
    assert portable.sha256_file(path) == hashlib.sha256(payload).hexdigest()


def test_package_list_drops_local_paths():
    portable = _load("build_portable", "build_portable.py")
    cleaned = portable._packages_without_local_paths(
        [
            {
                "name": "yt-dlp",
                "version": "1",
                "editable_project_location": "/tmp/checkout",
            }
        ]
    )
    assert cleaned == [{"name": "yt-dlp", "version": "1"}]


def test_iss_is_per_user_and_associations_are_opt_in():
    text = (ROOT / "scripts" / "windows" / "installer.iss").read_text(encoding="utf-8")
    assert "PrivilegesRequired=lowest" in text
    assert r"{localappdata}\Programs\GridPlayer Alabaster" in text
    assert "{autopf}" not in text
    assert "AppId={{5E9EFBF1-5CB1-4898-BF59-6CA87176891D}" in text
    assert 'Name: "fileassoc"' in text
    assert "Flags: unchecked" in text
    assert "{APP_FILE_ASSOCIATIONS}" in text
    assert "{APP_EXE_NAME}.exe" in text
    assert "AppPublisher=XDevMatt" in text
    assert "AppVersion={ALABASTER_VERSION}" in text
    assert "source_commit {ALABASTER_COMMIT}" in text
    assert "@" not in text


def test_associations_point_at_alabaster_and_do_not_shadow_upstream(associations):
    text = associations.associations_text()
    assert r"{app}\Alabaster.exe" in text
    assert "GridPlayer.exe" not in text
    assert "Tasks: fileassoc" in text
    assert "HKCU" in text
    assert "HKCR" not in text
    assert "HKA" not in text
    assert 'Subkey: "Software\\Classes\\.mp4"' not in text
    assert 'Subkey: "Software\\Classes\\.gpls"' not in text
    assert "GridPlayerAlabaster.mp4" in text
    assert "Classes\\GridPlayer." not in text
    assert ";;" not in text
    assert "; ;" not in text
    assert text.count("Tasks: fileassoc") == text.count("Root:")


def test_rendered_script_carries_the_stamp(installer, associations, tmp_path):
    identity = _load("build_identity", "build_identity.py")
    stamp = {
        "version": "0.2beta_rc1",
        "version_numeric": "0.2.0.0",
        "source_commit": "c" * 40,
    }
    tokens = installer.installer_tokens(
        stamp,
        source=tmp_path / "stage",
        constants=identity.version_constants(),
    )
    text = installer.render_iss(
        (ROOT / "scripts" / "windows" / "installer.iss").read_text(encoding="utf-8"),
        tokens,
    )
    text = text.replace("{APP_FILE_ASSOCIATIONS}", associations.associations_text())
    assert "AppVersion=0.2beta_rc1" in text
    assert "c" * 40 in text
    assert "PrivilegesRequired=lowest" in text
    assert "{ALABASTER_" not in text
    assert "{APP_" not in text
    assert r"{app}\Alabaster.exe" in text
    assert "Tasks: fileassoc" in text
    registry = text.split("[Registry]", 1)[1]
    assert "GridPlayer.exe" not in registry


def test_installer_source_drops_portable_mode_files(installer, tmp_path):
    stage = tmp_path / "stage"
    (stage / "portable_data").mkdir(parents=True)
    (stage / "portable_data" / "README.txt").write_text("x", encoding="utf-8")
    (stage / "README.txt").write_text("portable", encoding="utf-8")
    (stage / "version.txt").write_text("v", encoding="utf-8")
    (stage / "Alabaster.exe").write_bytes(b"")
    (stage / "libVLC").mkdir()
    (stage / "libVLC" / "libvlc.dll").write_bytes(b"")
    (stage / "BUILD.json").write_text("{}", encoding="utf-8")
    (stage / "lib").mkdir()
    (stage / "lib" / "keep.dll").write_bytes(b"")
    dest = tmp_path / "out"
    installer.prepare_installer_source(stage, dest)
    assert (dest / "Alabaster.exe").is_file()
    assert (dest / "libVLC" / "libvlc.dll").is_file()
    assert (dest / "BUILD.json").is_file()
    assert (dest / "lib" / "keep.dll").is_file()
    assert not (dest / "portable_data").exists()
    assert not (dest / "README.txt").exists()
    assert not (dest / "version.txt").exists()


def test_banned_files_are_refused(installer, tmp_path):
    (tmp_path / "ffmpeg.exe").write_bytes(b"")
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "yt-dlp.exe").write_bytes(b"")
    found = {path.name for path in installer.banned_files(tmp_path)}
    assert found == {"ffmpeg.exe", "yt-dlp.exe"}


def test_identity_mismatch_is_rejected(installer):
    with pytest.raises(SystemExit):
        installer.assert_same_identity(
            {"version": "0.2beta_rc1", "source_commit": "a" * 40},
            {"version": "0.2beta_rc1", "source_commit": "b" * 40},
        )


def test_version_from_build_json(tmp_path):
    path = tmp_path / "BUILD.json"
    path.write_text(json.dumps({"version": " 9.9test "}), encoding="utf-8")
    assert version_from_build_json(path) == "9.9test"
    assert version_from_build_json(tmp_path / "missing.json") is None


def test_reported_version_reads_the_installed_stamp(monkeypatch, tmp_path):
    path = tmp_path / "BUILD.json"
    path.write_text(json.dumps({"version": "9.9test"}), encoding="utf-8")
    monkeypatch.setattr(
        "gridplayer.build_info.installed_build_json",
        lambda: path,
    )
    assert reported_version() == "9.9test"


def test_reported_version_uses_the_fork_version_from_source(monkeypatch):
    monkeypatch.setattr("gridplayer.build_info.installed_build_json", lambda: None)
    assert reported_version() == __fork_version__


def test_frozen_stdout_is_unchanged_for_a_source_run():
    import sys

    before = sys.stdout
    use_frozen_stdout()
    assert sys.stdout is before


def test_smoke_script_covers_install_version_and_uninstall():
    text = (ROOT / "scripts" / "windows" / "smoke_installer.ps1").read_text(
        encoding="utf-8"
    )
    assert "--version" in text
    assert "BUILD.json" in text
    assert "/VERYSILENT" in text
    assert "Alabaster.exe" in text
    assert "GridPlayer.exe" in text
    assert "fileassoc" in text
    assert "libvlc.dll" in text
    for name in ("ffmpeg.exe", "ffprobe.exe", "yt-dlp.exe", "deno.exe"):
        assert name in text


def test_iscc_command_uses_one_slash():
    installer = _load("build_installer", "build_installer.py")
    command = installer.iscc_command(
        Path("ISCC.exe"),
        "GridPlayer-Alabaster-0.2beta_rc1-win64-install",
        Path("a.iss"),
    )
    assert command[1] == "/Odist"
    assert command[2] == "/FGridPlayer-Alabaster-0.2beta_rc1-win64-install"
    assert all(not part.startswith("//") for part in command)


def test_workflow_uploads_artifacts_and_does_not_publish():
    text = (ROOT / ".github" / "workflows" / "win64-installer.yml").read_text(
        encoding="utf-8"
    )
    assert "windows-latest" in text
    assert "build_portable.py" in text
    assert "build_installer.py" in text
    assert "smoke_installer.ps1" in text
    assert "upload-artifact" in text
    assert "softprops/action-gh-release" not in text
    assert "gh release" not in text


def test_portable_builder_stamps_build_json():
    text = (ROOT / "scripts" / "windows" / "build_portable.py").read_text(
        encoding="utf-8"
    )
    assert "write_identity" in text
    assert "shipped_build_record" in text
    assert '"APP_EXE_NAME": exe_name' in text
