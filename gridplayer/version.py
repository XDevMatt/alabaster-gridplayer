import json
import sys
from pathlib import Path

__app_name__ = "GridPlayer"
__display_name__ = "GridPlayer Alabaster"
__author_name__ = "vzhd1701"
__author_contact__ = "vzhd1701@gmail.com"
__app_id__ = "com.vzhd1701.gridplayer"
__version__ = "0.5.5"
__version_date__ = "2026-07-24"
# The fork's repository: the one place to change when the repo moves.
# A literal string: scripts/init_app_vars.sh reads it with sed.
__app_url__ = "https://github.com/XDevMatt/alabaster-gridplayer"
__app_license_url__ = "https://www.gnu.org/licenses/gpl-3.0.html"
# bug reports go to the fork, never to upstream; nothing is sent by the app
__app_bugtracker_url__ = f"{__app_url__}/issues"
__app_new_issue_url__ = f"{__app_url__}/issues/new"

# GridPlayer Alabaster is a modified version of GridPlayer by vzhd1701.
# __app_name__, __author_name__ and __app_id__ above stay upstream's (app ids,
# build scripts, log file name).
# The fork's own settings folder and single-instance pipe, so it runs next to
# upstream GridPlayer without sharing settings or catching its files. Do not
# revert these when merging upstream.
# Qt application name, so the settings folder is
# %APPDATA%\vzhd1701\GridPlayer-Alabaster (upstream: ...\GridPlayer)
__settings_name__ = "GridPlayer-Alabaster"
# \\.\pipe\<name> on Windows, <name>.socket on Linux (upstream: gridplayer-fileopen)
__instance_name__ = "gridplayer-alabaster-fileopen"
__upstream_name__ = "GridPlayer"
# The Windows program file is Alabaster.exe, never GridPlayer.exe: upstream's
# program has that name, and taskkill, Task Manager and the per-executable
# registry keys go by it. Decoder processes are the same file, so they show
# as Alabaster.exe too. Folder, settings and ids are unchanged.
__exe_name__ = "Alabaster"
__upstream_author__ = "vzhd1701"
__upstream_url__ = "https://github.com/vzhd1701/gridplayer"
__upstream_version__ = __version__
__fork_author__ = "XDevMatt"


def build_json_paths() -> list[Path]:
    """Where a release label may be written. The first file with a version wins.

    A portable zip carries BUILD.json beside the program. A source checkout
    and a frozen bundle carry gridplayer/BUILD.json. A dependency list with
    no version is skipped, so that file does not hide the release label.
    """

    paths: list[Path] = []
    if getattr(sys, "frozen", False):
        paths.append(Path(sys.executable).resolve().parent / "BUILD.json")
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            root = Path(meipass)
            paths.append(root / "gridplayer" / "BUILD.json")
            paths.append(root / "BUILD.json")
    paths.append(Path(__file__).resolve().parent / "BUILD.json")
    return paths


def _load_build(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if isinstance(data, dict):
        return data
    return None


def _version_text(info: dict | None) -> str:
    if not info:
        return ""
    version = info.get("version")
    if isinstance(version, str) and version.strip():
        return version.strip()
    return ""


def fork_version() -> str:
    """The release label in BUILD.json.

    About, ``--version``, and the startup log read this. gridplayer/BUILD.json
    in the source tree is the copy that is checked in.
    """

    for path in build_json_paths():
        version = _version_text(_load_build(path))
        if version:
            return version
    raise RuntimeError(
        "BUILD.json has no release version. "
        "Expected a version field in gridplayer/BUILD.json."
    )


def packaged_manifest(
    *,
    commit: str,
    python: str,
    packages: list,
    repository: str,
) -> dict:
    """BUILD.json for a portable zip: the release label plus dependency versions."""

    version = fork_version()
    product = "GridPlayer Alabaster"
    for path in build_json_paths():
        info = _load_build(path)
        name = info.get("product") if info else None
        if _version_text(info) and isinstance(name, str) and name.strip():
            product = name.strip()
            break
    return {
        "product": product,
        "version": version,
        "source_commit": commit,
        "source_repository": repository,
        "python": python,
        "packages": packages,
    }


# Loaded from BUILD.json so a release bump is one file, not a stale literal.
__fork_version__ = fork_version()
