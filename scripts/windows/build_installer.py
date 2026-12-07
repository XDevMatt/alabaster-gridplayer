"""Build the Win64 Inno Setup installer from the portable stage.

Run after scripts/windows/build_portable.py. The installer tree is that
stage without portable_data (so the installed app uses the
GridPlayer-Alabaster settings folder), the portable README, and version.txt.
VLC stays; ffmpeg, yt-dlp.exe and Deno are refused if they show up.

--from-pyinstaller-dist reads dist/GridPlayer instead, which is what
scripts/windows/build_packages.sh produces. Requires Inno Setup 6 (ISCC.exe)
on Windows.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.windows.build_identity import write_identity  # noqa: E402

PORTABLE_NAME = "GridPlayer-Alabaster-portable"
STAGE = ROOT / "build" / "portable-stage" / PORTABLE_NAME
PYINSTALLER_DIST = ROOT / "dist" / "GridPlayer"
INSTALLER_SRC = ROOT / "build" / "installer-src"
ISS_TEMPLATE = ROOT / "scripts" / "windows" / "installer.iss"
RENDERED_ISS = ROOT / "build" / "installer.iss"
EXCLUDE_AT_ROOT = frozenset({"portable_data", "README.txt", "version.txt"})
BANNED_NAMES = frozenset(
    {"ffmpeg.exe", "ffprobe.exe", "yt-dlp.exe", "deno.exe", "gridplayer.exe"}
)
_ISS_TOKENS = (
    "{ALABASTER_VERSION_NUMERIC}",
    "{ALABASTER_VERSION}",
    "{ALABASTER_COMMIT}",
    "{APP_DISP_NAME}",
    "{APP_URL}",
    "{APP_EXE_NAME}",
    "{APP_ID}",
    "{APP_SRC}",
)


def prepare_installer_source(stage: Path, dest: Path) -> None:
    """Copy the portable stage, leaving out portable-mode-only files."""

    if dest.exists():
        shutil.rmtree(dest)
    stage = stage.resolve()

    def ignore(directory, names):
        if Path(directory).resolve() == stage:
            return [name for name in names if name in EXCLUDE_AT_ROOT]
        return []

    shutil.copytree(stage, dest, ignore=ignore)


def render_iss(template: str, tokens: dict[str, str]) -> str:
    text = template
    for key in _ISS_TOKENS:
        if key not in tokens:
            raise SystemExit(f"installer token {key} was not provided")
        text = text.replace(key, tokens[key])
    return text


def installer_tokens(
    identity: dict, *, source: Path, constants: dict[str, str]
) -> dict:
    source_text = str(source.resolve())
    if '"' in source_text:
        raise SystemExit(f"installer source path contains a quote: {source_text}")
    return {
        "{ALABASTER_VERSION_NUMERIC}": identity["version_numeric"],
        "{ALABASTER_VERSION}": identity["version"],
        "{ALABASTER_COMMIT}": identity["source_commit"],
        "{APP_DISP_NAME}": constants["__display_name__"],
        "{APP_URL}": constants["__app_url__"],
        "{APP_EXE_NAME}": constants["__exe_name__"],
        "{APP_ID}": constants["__app_id__"],
        "{APP_SRC}": source_text,
    }


def assert_same_identity(stamp: dict, shipped: dict) -> None:
    for key in (
        "product",
        "version",
        "version_numeric",
        "source_commit",
        "source_repository",
    ):
        if stamp.get(key) != shipped.get(key):
            raise SystemExit(
                f"{key} differs between gridplayer/BUILD.json ({stamp.get(key)!r})"
                f" and the portable BUILD.json ({shipped.get(key)!r})"
            )


def banned_files(source: Path) -> list[Path]:
    return [
        path
        for path in source.rglob("*")
        if path.is_file() and path.name.lower() in BANNED_NAMES
    ]


def apply_arch(text: str, arch: str) -> tuple[str, str]:
    if arch == "win32":
        text = text.replace("ArchitecturesAllowed=x64", "ArchitecturesAllowed=x86")
        text = text.replace(
            "ArchitecturesInstallIn64BitMode=x64",
            "ArchitecturesInstallIn64BitMode=x86",
        )
        text = text.replace(
            "Flags: nowait postinstall skipifsilent 64bit",
            "Flags: nowait postinstall skipifsilent",
        )
        return text, "win32-install"
    if arch != "win64":
        raise SystemExit(f"unsupported BUILD_ARCH {arch!r}")
    return text, "win64-install"


def find_iscc() -> Path:
    env = os.environ.get("ISCC", "")
    if env and Path(env).is_file():
        return Path(env)
    found = shutil.which("ISCC")
    if found:
        return Path(found)
    for candidate in (
        Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
        Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    ):
        if candidate.is_file():
            return candidate
    raise SystemExit(
        "Inno Setup 6 compiler (ISCC.exe) was not found. Install innosetup or set ISCC."
    )


def _output_filename(version: str, suffix: str) -> str:
    safe = "".join(char if char.isalnum() or char in "._-" else "_" for char in version)
    return f"GridPlayer-Alabaster-{safe}-{suffix}"


def iscc_command(iscc: Path, filename: str, script: Path) -> list[str]:
    """ISCC takes one slash. ``//O`` is reported as an unknown option."""

    return [str(iscc), "/Odist", f"/F{filename}", str(script)]


def build(*, from_pyinstaller_dist: bool) -> Path:
    if sys.platform != "win32":
        raise SystemExit("The installer is built on Windows.")
    import json

    from scripts.windows.build_identity import version_constants
    from scripts.windows.generate_file_associations import (
        associations_text,
        replace_in_file,
    )

    identity = write_identity()
    constants = version_constants()
    exe_name = constants["__exe_name__"]
    if from_pyinstaller_dist:
        source = PYINSTALLER_DIST
        if not source.is_dir():
            raise SystemExit(f"PyInstaller output is missing: {source}")
        shutil.copyfile(ROOT / "gridplayer" / "BUILD.json", source / "BUILD.json")
    else:
        if not STAGE.is_dir():
            raise SystemExit(
                "Portable stage is missing. Run scripts/windows/build_portable.py first."
            )
        shipped = json.loads((STAGE / "BUILD.json").read_text(encoding="utf-8"))
        assert_same_identity(identity, shipped)
        prepare_installer_source(STAGE, INSTALLER_SRC)
        source = INSTALLER_SRC
    exe = source / f"{exe_name}.exe"
    if not exe.is_file():
        raise SystemExit(f"missing {exe}")
    if not (source / "libVLC" / "libvlc.dll").is_file():
        raise SystemExit(f"libVLC is not in {source}")
    found = banned_files(source)
    if found:
        raise SystemExit(
            "refusing to package " + ", ".join(path.name for path in found)
        )
    if (source / "portable_data").exists():
        raise SystemExit("installer source still contains portable_data")

    arch = os.environ.get("BUILD_ARCH", "win64")
    text, suffix = apply_arch(ISS_TEMPLATE.read_text(encoding="utf-8"), arch)
    text = render_iss(
        text, installer_tokens(identity, source=source, constants=constants)
    )
    RENDERED_ISS.parent.mkdir(parents=True, exist_ok=True)
    RENDERED_ISS.write_text(text, encoding="utf-8")
    replace_in_file(RENDERED_ISS, "{APP_FILE_ASSOCIATIONS}", associations_text())
    rendered = RENDERED_ISS.read_text(encoding="utf-8")
    if "{APP_" in rendered or "{ALABASTER_" in rendered:
        raise SystemExit("installer script still has unreplaced tokens")
    filename = _output_filename(identity["version"], suffix)
    iscc = find_iscc()
    (ROOT / "dist").mkdir(parents=True, exist_ok=True)
    subprocess.run(iscc_command(iscc, filename, RENDERED_ISS), cwd=ROOT, check=True)
    installer = ROOT / "dist" / f"{filename}.exe"
    if not installer.is_file():
        raise SystemExit(f"ISCC did not write {installer}")
    print(f"Installer: {installer}")
    return installer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--from-pyinstaller-dist",
        action="store_true",
        help="package dist/GridPlayer instead of the portable stage",
    )
    args = parser.parse_args(argv)
    build(from_pyinstaller_dist=args.from_pyinstaller_dist)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
