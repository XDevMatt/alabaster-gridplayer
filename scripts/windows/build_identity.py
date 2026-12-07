"""Stamp gridplayer/BUILD.json for the Win64 portable and installer.

The file is generated at package time and is not committed. Its version is
__fork_version__ (what Alabaster.exe --version prints) and its source_commit
is the git HEAD being packaged. The portable BUILD.json and the installer
version resource copy those fields from here.
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IDENTITY_PATH = ROOT / "gridplayer" / "BUILD.json"
_HEX = frozenset("0123456789abcdef")


def version_constants() -> dict[str, str]:
    """String constants assigned in gridplayer/version.py."""

    tree = ast.parse((ROOT / "gridplayer" / "version.py").read_text(encoding="utf-8"))
    found: dict[str, str] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Constant):
            continue
        if not isinstance(node.value.value, str):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name):
                found[target.id] = node.value.value
    return found


def fork_version() -> str:
    version = version_constants().get("__fork_version__", "")
    if not version:
        raise SystemExit("gridplayer/version.py has no __fork_version__")
    return version


def numeric_version(version: str) -> str:
    """Four numeric parts for the installer's binary version resource.

    0.2beta_rc1 becomes 0.2.0.0. Parts that do not start with a digit stop
    the parse; missing parts are zero.
    """

    parts: list[str] = []
    for piece in version.split("."):
        digits = ""
        for char in piece:
            if char.isdigit():
                digits += char
            else:
                break
        if not digits:
            break
        parts.append(str(int(digits)))
    while len(parts) < 4:
        parts.append("0")
    return ".".join(parts[:4])


def git_commit() -> str:
    output = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if len(output) != 40 or any(char not in _HEX for char in output):
        raise SystemExit(f"git rev-parse HEAD returned {output!r}")
    return output


def identity_record(*, version: str | None = None, commit: str | None = None) -> dict:
    constants = version_constants()
    return {
        "product": constants.get("__display_name__", "GridPlayer Alabaster"),
        "version": version if version is not None else fork_version(),
        "version_numeric": numeric_version(
            version if version is not None else fork_version()
        ),
        "source_commit": commit if commit is not None else git_commit(),
        "source_repository": constants.get(
            "__app_url__", "https://github.com/XDevMatt/alabaster-gridplayer"
        ),
    }


def shipped_build_record(identity: dict, *, python: str, packages: list) -> dict:
    """Portable and installer BUILD.json: the stamp plus the Python packages."""

    return {
        "product": identity["product"],
        "version": identity["version"],
        "version_numeric": identity["version_numeric"],
        "source_commit": identity["source_commit"],
        "source_repository": identity["source_repository"],
        "python": python,
        "packages": packages,
    }


def write_identity(
    path: Path | None = None,
    *,
    version: str | None = None,
    commit: str | None = None,
) -> dict:
    record = identity_record(version=version, commit=commit)
    target = Path(path) if path is not None else IDENTITY_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def read_identity(path: Path | None = None) -> dict:
    target = Path(path) if path is not None else IDENTITY_PATH
    data = json.loads(target.read_text(encoding="utf-8"))
    for key in (
        "product",
        "version",
        "version_numeric",
        "source_commit",
        "source_repository",
    ):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise SystemExit(f"{target} is missing {key}")
    return data


def _shell_assignments(record: dict) -> str:
    version = record["version"]
    numeric = record["version_numeric"]
    commit = record["source_commit"]
    for label, value in (
        ("version", version),
        ("version_numeric", numeric),
        ("source_commit", commit),
    ):
        if any(char in value for char in "\n\r'\"$`\\"):
            raise SystemExit(f"{label} is not safe to export: {value!r}")
    return (
        f"ALABASTER_VERSION='{version}'\n"
        f"ALABASTER_VERSION_NUMERIC='{numeric}'\n"
        f"ALABASTER_COMMIT='{commit}'\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="write gridplayer/BUILD.json"
    )
    parser.add_argument(
        "--sh",
        action="store_true",
        help="print ALABASTER_* shell assignments",
    )
    args = parser.parse_args(argv)
    record = write_identity() if args.write or args.sh else identity_record()
    if args.sh:
        print(_shell_assignments(record), end="")
    else:
        print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
