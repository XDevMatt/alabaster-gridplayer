"""The release label lives in BUILD.json, and the displays read it from there."""

import json

import pytest

from gridplayer import version
from gridplayer.main.init_cli import init_cli_args


def test_a_dependency_list_does_not_hide_the_release(tmp_path, monkeypatch):
    bare = tmp_path / "BUILD.json"
    bare.write_text(
        json.dumps({"product": "GridPlayer Alabaster", "packages": []}),
        encoding="utf-8",
    )
    release = tmp_path / "source.json"
    release.write_text(
        json.dumps({"product": "GridPlayer Alabaster", "version": "from-build"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(version, "build_json_paths", lambda: [bare, release])

    assert version.fork_version() == "from-build"


def test_a_blank_version_is_skipped(tmp_path, monkeypatch):
    blank = tmp_path / "blank.json"
    blank.write_text(json.dumps({"version": "  "}), encoding="utf-8")
    release = tmp_path / "BUILD.json"
    release.write_text(json.dumps({"version": "0.2beta_rc2"}), encoding="utf-8")
    monkeypatch.setattr(version, "build_json_paths", lambda: [blank, release])

    assert version.fork_version() == "0.2beta_rc2"


def test_no_release_label_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(
        version, "build_json_paths", lambda: [tmp_path / "missing.json"]
    )

    with pytest.raises(RuntimeError, match=r"BUILD\.json"):
        version.fork_version()


def test_the_portable_record_carries_the_release(tmp_path, monkeypatch):
    bare = tmp_path / "deps.json"
    bare.write_text(json.dumps({"packages": [{"name": "local"}]}), encoding="utf-8")
    release = tmp_path / "BUILD.json"
    release.write_text(
        json.dumps({"product": "GridPlayer Alabaster", "version": "0.2beta_rc2"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(version, "build_json_paths", lambda: [bare, release])

    record = version.packaged_manifest(
        commit="abc123",
        python="3.12.0",
        packages=[{"name": "PyQt5", "version": "5.15.11"}],
        repository="https://github.com/XDevMatt/alabaster-gridplayer",
    )

    assert record["version"] == "0.2beta_rc2"
    assert record["product"] == "GridPlayer Alabaster"
    assert record["source_commit"] == "abc123"
    assert record["source_repository"] == (
        "https://github.com/XDevMatt/alabaster-gridplayer"
    )
    assert record["python"] == "3.12.0"
    assert record["packages"] == [{"name": "PyQt5", "version": "5.15.11"}]


def test_version_flag_reads_build_json(tmp_path, monkeypatch, capsys):
    path = tmp_path / "BUILD.json"
    path.write_text(json.dumps({"version": "rc-from-file"}), encoding="utf-8")
    monkeypatch.setattr(version, "build_json_paths", lambda: [path])
    monkeypatch.setattr("sys.argv", ["gridplayer", "--version"])

    with pytest.raises(SystemExit) as escaped:
        init_cli_args()

    assert escaped.value.code == 0
    assert "rc-from-file" in capsys.readouterr().out
    assert "0.2beta_rc1" not in capsys.readouterr().out
