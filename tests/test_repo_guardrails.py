"""Repo guardrails: bundling, leaked home paths, silent test skips, fork invariants.

These checks run in the default pytest suite and in the CI lint job. A
failure names the file and the rule, so a later change cannot quietly
drop an Alabaster invariant.
"""

from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# Command-line tools Alabaster does not ship. The yt-dlp Python module is a
# dependency; the yt-dlp program is not.
FORBIDDEN_TOOL_STEMS = frozenset({"ffmpeg", "ffprobe", "yt-dlp", "yt_dlp", "deno"})

PACKAGING_PREFIXES = ("scripts/", "packaging/")
PACKAGING_FILES = frozenset({"justfile"})
PACKAGING_SUFFIXES = frozenset(
    {".sh", ".ps1", ".spec", ".iss", ".yml", ".yaml", ".nuspec", ".py", ""}
)

# Home-directory names that are placeholders or well-known system folders,
# not a person who checked the tree out.
ALLOWED_HOME_NAMES = frozenset(
    {
        "user",
        "username",
        "example",
        "test",
        "tester",
        "mock",
        "you",
        "owner",
        "name",
        "someone",
        "public",
        "default",
        "default user",
        "all users",
        "shared",
    }
)

# A real account name, not regex syntax or a path fragment.
HOME_NAME = r"[A-Za-z0-9._-]+|<[A-Za-z0-9._-]+>"

HOME_PATH = re.compile(
    rf"""(?ix)
    (?:
        [A-Z]:[\\/]Users[\\/](?P<win>{HOME_NAME})
      | /Users/(?P<mac>{HOME_NAME})
      | /home/(?P<unix>{HOME_NAME})
    )
    """
)

# skip / skipif / xfail / pytest.skip that already exist, each with the
# reason it is allowed. A new marker fails until it is added here.
ALLOWED_TEST_SKIPS = frozenset(
    {
        (
            "tests/real_app/test_exit.py",
            "skipif",
            "<module>",
            "X11 and /proc",
        ),
        (
            "tests/real_app/test_exit.py",
            "skipif",
            "<module>",
            "needs an X display",
        ),
        (
            "tests/real_app/test_exit.py",
            "skipif",
            "<module>",
            "needs ffmpeg",
        ),
        (
            "tests/real_app/test_exit.py",
            "skipif",
            "<module>",
            "needs xdotool",
        ),
        (
            "tests/real_app/test_exit.py",
            "skipif",
            "<module>",
            "needs libX11",
        ),
        (
            "tests/real_app/test_explorer_multiselect.py",
            "skipif",
            "<module>",
            "X11",
        ),
        (
            "tests/real_app/test_explorer_multiselect.py",
            "skipif",
            "<module>",
            "needs an X display",
        ),
        (
            "tests/real_app/test_explorer_multiselect.py",
            "skipif",
            "<module>",
            "needs ffmpeg",
        ),
        (
            "tests/real_app/test_scenarios.py",
            "skipif",
            "<module>",
            "needs ffmpeg",
        ),
        (
            "tests/real_app/test_scenarios.py",
            "xfail",
            "test_scenario",
            "KNOWN_BUGS[name]",
        ),
        (
            "tests/real_app/test_separate_media_vlc.py",
            "skipif",
            "<module>",
            "needs ffmpeg",
        ),
        (
            "tests/test_copy_video.py",
            "skipif",
            "TestTheMimeData.test_explorer_told_to_paste_a_copy",
            "Explorer only",
        ),
        (
            "tests/test_copy_video.py",
            "skipif",
            "TestTheMimeData.test_no_drop_effect_away_from_windows",
            "away from Windows",
        ),
        (
            "tests/test_exit_hang.py",
            "skip_call",
            "unix_pipe",
            "the Unix socket; the named pipe has tests of its own",
        ),
        (
            "tests/test_exit_hang.py",
            "skip_call",
            "TestTheInstancePipe.test_the_name_is_not_there_until_a_connect_is_taken",
            "Unix socket",
        ),
        (
            "tests/test_exit_hang.py",
            "skip_call",
            "TestTheInstancePipe.test_a_client_gives_up_on_a_socket_nobody_serves",
            "Unix socket",
        ),
        (
            "tests/test_exit_hang.py",
            "skipif",
            "TestTheNamedPipe",
            "Windows named pipe",
        ),
        (
            "tests/test_instance_election.py",
            "skipif",
            "<module>",
            "the socket and its lock",
        ),
        (
            "tests/test_menu_locations.py",
            "skipif",
            "TestShowInFolder.test_without_a_session_bus_linux_opens_the_folder",
            "QtDBus",
        ),
        (
            "tests/test_next_file.py",
            "skipif",
            "TestWhatIsFound.test_a_leading_dot_hides_one",
            "a dot hides nothing there",
        ),
        (
            "tests/test_next_file.py",
            "skipif",
            "TestWhatIsFound.test_on_windows_a_leading_dot_hides_nothing",
            "Windows hides by attribute",
        ),
        (
            "tests/test_next_file.py",
            "skipif",
            "TestWhatIsFound.test_one_windows_hides_is_passed_over",
            "Windows attributes",
        ),
        (
            "tests/test_next_file.py",
            "skipif",
            "TestLinks.test_a_link_to_a_folder_above_is_not_followed",
            "symlinks need privileges",
        ),
        (
            "tests/test_next_file.py",
            "skipif",
            "TestLinks.test_a_junction_to_a_folder_above_is_not_followed",
            "junctions are Windows'",
        ),
        (
            "tests/test_next_file.py",
            "skipif",
            "TestNamesAlikeButForTheCase",
            "case counts elsewhere",
        ),
        (
            "tests/test_orphan_prevention.py",
            "skipif",
            "test_job_terminates_its_processes_when_it_is_dropped",
            "job objects are Windows only",
        ),
        (
            "tests/test_orphan_prevention.py",
            "skipif",
            "test_parent_death_signal_is_armed",
            "PR_SET_PDEATHSIG is Linux only",
        ),
        (
            "tests/test_plugins.py",
            "skipif",
            "test_importing_the_client_does_not_listen",
            "psutil is not installed",
        ),
        (
            "tests/test_safe_shared_memory.py",
            "skipif",
            "<module>",
            "POSIX shared memory",
        ),
        (
            "tests/test_single_instance.py",
            "skipif",
            "test_listener_rejects_pickle_on_the_pipe",
            "Windows named pipe",
        ),
        (
            "tests/test_single_instance.py",
            "skipif",
            "test_old_multiprocessing_client_cannot_use_the_pipe",
            "Windows named pipe",
        ),
        (
            "tests/test_single_instance.py",
            "skipif",
            "test_listener_accepts_json_list_of_real_files",
            "Windows named pipe",
        ),
        (
            "tests/test_single_instance.py",
            "skipif",
            "test_listener_rejects_malformed_json_on_the_pipe",
            "Windows named pipe",
        ),
        (
            "tests/test_stealth_sockets.py",
            "skip_call",
            "_connections",
            "psutil is not installed",
        ),
        (
            "tests/test_stealth_sockets.py",
            "skipif",
            "test_this_process_has_no_listen_sockets_at_import",
            "uses WinError-free local bind check",
        ),
        (
            "tests/test_subtitlecat_client.py",
            "skipif",
            "test_live_sintel_or_no_session",
            "set GRIDPLAYER_SUBTITLECAT_LIVE=1 to search SubtitleCat",
        ),
        (
            "tests/test_tray.py",
            "skipif",
            "TestTrayIcon.test_clicked",
            "macOS opens the menu on a click",
        ),
        (
            "tests/test_win32_com.py",
            "skipif",
            "<module>",
            "COM is Windows only",
        ),
    }
)

SKIP_MARKS = frozenset({"skip", "skipif", "xfail"})
SKIP_CALLS = frozenset({"skip", "xfail", "importorskip"})

BUNDLE_ACTION = re.compile(
    r"""(?ix)
    (?:
        (?:^|[\s;&|])(?:copy|cp|mv|install|xcopy|copy-item)\b
      | \bshutil\.copy\w*\b
      | \b(?:wget|curl|invoke-webrequest)\b
      | \b(?:binaries|datas|add_data|add_binary)\s*=
      | \bSource:
      | \bstage-packages:
    )
    .{0,160}
    \b(?:ffmpeg|ffprobe|yt-dlp|deno)(?:\.exe)?\b
    """
)

EXECUTABLE_MAGIC = (
    b"MZ",
    b"\x7fELF",
    b"\xca\xfe\xba\xbe",
    b"\xcf\xfa\xed\xfe",
    b"\xfe\xed\xfa\xce",
    b"\xfe\xed\xfa\xcf",
)


def _tracked_files() -> list[str]:
    try:
        listed = subprocess.check_output(
            ["git", "ls-files", "-z"],
            cwd=ROOT,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        pytest.fail(f"git ls-files failed, cannot audit the tracked tree: {exc}")
    return [path for path in listed.split("\0") if path]


def _read_text(rel: str) -> str | None:
    path = ROOT / rel
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _is_placeholder_home_name(name: str) -> bool:
    lowered = name.lower()
    if lowered in ALLOWED_HOME_NAMES:
        return True
    return name.startswith("<") and name.endswith(">")


def personal_home_paths(text: str) -> list[str]:
    found = []
    for match in HOME_PATH.finditer(text):
        name = next(group for group in match.group("win", "mac", "unix") if group)
        if _is_placeholder_home_name(name):
            continue
        found.append(match.group(0))
    return found


def _tool_stem(filename: str) -> str:
    stem = Path(filename).name.lower()
    if stem.endswith(".exe"):
        stem = stem[: -len(".exe")]
    return stem


def _is_packaging_file(rel: str) -> bool:
    if rel in PACKAGING_FILES:
        return True
    if not rel.startswith(PACKAGING_PREFIXES):
        return False
    return Path(rel).suffix.lower() in PACKAGING_SUFFIXES


def _is_comment_line(line: str) -> bool:
    stripped = line.lstrip()
    return stripped.startswith(("#", ";", "//", "rem ", "REM "))


def packaging_bundle_hits(rel: str, text: str) -> list[str]:
    hits = []
    for number, line in enumerate(text.splitlines(), 1):
        if _is_comment_line(line):
            continue
        # Snap prime rules that *remove* a tool are the opposite of bundling.
        if re.search(r"-\s*-bin/(?:ffmpeg|ffprobe|yt-dlp|deno)\b", line):
            continue
        # Chocolatey dependencies install tools on the machine; they do not
        # put those programs inside the Alabaster package.
        if re.search(r'<dependency\s+id="(?:ffmpeg|ffprobe|yt-dlp|deno)"', line):
            continue
        if BUNDLE_ACTION.search(line):
            hits.append(f"{rel}:{number}:{line.strip()}")
    return hits


def _attr_chain(node: ast.AST) -> list[str] | None:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return list(reversed(parts))
    return None


def _mark_kind(node: ast.AST) -> str | None:
    chain = _attr_chain(node)
    if (
        chain
        and len(chain) >= 3
        and chain[-3] == "pytest"
        and chain[-2] == "mark"
        and chain[-1] in SKIP_MARKS
    ):
        return chain[-1]
    return None


def _reason_of(call: ast.Call) -> str:
    for keyword in call.keywords:
        if keyword.arg == "reason":
            if isinstance(keyword.value, ast.Constant) and isinstance(
                keyword.value.value, str
            ):
                return keyword.value.value
            return ast.unparse(keyword.value)
    if (
        call.args
        and isinstance(call.args[0], ast.Constant)
        and isinstance(call.args[0].value, str)
    ):
        return call.args[0].value
    return ""


class _SkipCollector(ast.NodeVisitor):
    def __init__(self, rel: str):
        self.rel = rel
        self.stack: list[str] = []
        self.found: list[tuple[str, str, str, str]] = []

    def _qual(self) -> str:
        return ".".join(self.stack) if self.stack else "<module>"

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Call(self, node: ast.Call) -> None:
        kind = _mark_kind(node.func)
        if kind:
            self.found.append((self.rel, kind, self._qual(), _reason_of(node)))
        else:
            chain = _attr_chain(node.func)
            if (
                chain
                and chain[0] == "pytest"
                and chain[-1] in SKIP_CALLS
                and (len(chain) < 2 or chain[-2] != "mark")
            ):
                self.found.append(
                    (self.rel, f"{chain[-1]}_call", self._qual(), _reason_of(node))
                )
        self.generic_visit(node)


def collect_test_skips() -> set[tuple[str, str, str, str]]:
    found: set[tuple[str, str, str, str]] = set()
    for rel in _tracked_files():
        if not rel.startswith("tests/") or not rel.endswith(".py"):
            continue
        text = _read_text(rel)
        if text is None:
            continue
        collector = _SkipCollector(rel)
        collector.visit(ast.parse(text))
        found.update(collector.found)
    return found


def test_no_bundled_third_party_tool_binaries():
    hits = []
    for rel in _tracked_files():
        name = Path(rel).name
        if _tool_stem(name) in FORBIDDEN_TOOL_STEMS:
            hits.append(rel)
            continue
        path = ROOT / rel
        try:
            magic = path.read_bytes()[:4]
        except OSError:
            continue
        if any(magic.startswith(marker) for marker in EXECUTABLE_MAGIC) and (
            _tool_stem(name) in FORBIDDEN_TOOL_STEMS
        ):
            hits.append(rel)
    assert hits == [], (
        "Alabaster does not bundle ffmpeg, ffprobe, the yt-dlp program, or Deno. "
        "Remove these tracked files:\n  " + "\n  ".join(hits)
    )


def test_packaging_does_not_bundle_third_party_tools():
    hits = []
    for rel in _tracked_files():
        if not _is_packaging_file(rel):
            continue
        text = _read_text(rel)
        if text is None:
            continue
        hits.extend(packaging_bundle_hits(rel, text))

    win_spec = _read_text("scripts/pyinstaller/pyinstaller_win.spec")
    mac_spec = _read_text("scripts/pyinstaller/pyinstaller_mac.spec")
    assert win_spec is not None
    assert "binaries=[]" in win_spec.replace(" ", "")
    assert mac_spec is not None
    assert "binaries=[]" in mac_spec.replace(" ", "")

    snap = _read_text("scripts/snap/snapcraft.yaml")
    assert snap is not None
    assert "-bin/yt-dlp" in snap, (
        "the snap recipe must keep priming the yt-dlp program out of the package"
    )

    flatpak_vlc = _read_text("scripts/flatpak/libvlc/libvlc.yml")
    assert flatpak_vlc is not None
    if re.search(r"(?m)^- name: ffmpeg\s*$", flatpak_vlc):
        ffmpeg_block = flatpak_vlc.split("- name: ffmpeg", 1)[1]
        next_mod = re.search(r"(?m)^- name: ", ffmpeg_block)
        if next_mod:
            ffmpeg_block = ffmpeg_block[: next_mod.start()]
        assert "- /bin" in ffmpeg_block, (
            "flatpak may build FFmpeg libraries for libVLC, but the ffmpeg "
            "module must cleanup /bin so the CLI tools are not shipped"
        )

    assert hits == [], (
        "packaging or build scripts must not copy, download, or add ffmpeg, "
        "ffprobe, the yt-dlp program, or Deno into the app:\n  " + "\n  ".join(hits)
    )


def test_no_personal_home_paths_in_tracked_files():
    hits = []
    for rel in _tracked_files():
        text = _read_text(rel)
        if text is None:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            hits.extend(
                f"{rel}:{number}: {leaked}" for leaked in personal_home_paths(line)
            )
    assert hits == [], (
        "tracked files must not contain a personal home path. Use a "
        "placeholder such as <user>, example, %USERPROFILE%, or a test mock:\n  "
        + "\n  ".join(hits)
    )


def test_personal_home_path_scanner_flags_real_names_and_allows_placeholders():
    leaked_unix = "/home/" + "sam" + "/suru-template.png"
    leaked_win = "C:\\Users\\" + "matt" + "\\Videos"
    leaked_mac = "/Users/" + "matt" + "/Library"
    assert personal_home_paths(leaked_unix) == ["/home/" + "sam"]
    assert personal_home_paths(leaked_win) == ["C:\\Users\\" + "matt"]
    assert personal_home_paths(leaked_mac) == ["/Users/" + "matt"]
    assert personal_home_paths("/home/example/videos") == []
    assert personal_home_paths("/home/<user>/videos") == []
    assert personal_home_paths("%USERPROFILE%\\Videos") == []
    assert personal_home_paths("C:\\Users\\Public\\Desktop") == []
    assert personal_home_paths("/Users/Shared/file") == []


def test_skip_and_xfail_markers_match_the_audited_allowlist():
    found = collect_test_skips()
    extra = sorted(found - ALLOWED_TEST_SKIPS)
    missing = sorted(ALLOWED_TEST_SKIPS - found)
    assert extra == [], (
        "new pytest skip/skipif/xfail (or pytest.skip) is not on the audited "
        "allowlist in tests/test_repo_guardrails.py. Platform skipifs already "
        "in the tree are listed there; add a justified entry only after review:\n  "
        + "\n  ".join(
            f"{path} {kind} {qual} ({reason})" for path, kind, qual, reason in extra
        )
    )
    assert missing == [], (
        "the skip allowlist names markers that are no longer in the tests. "
        "Remove the stale entries:\n  "
        + "\n  ".join(
            f"{path} {kind} {qual} ({reason})" for path, kind, qual, reason in missing
        )
    )


def test_unconditional_skip_markers_are_not_allowlisted():
    skips = [entry for entry in ALLOWED_TEST_SKIPS if entry[1] == "skip"]
    assert skips == [], (
        "unconditional pytest.mark.skip hides a test on every platform. "
        "Restore the test or convert it to a justified skipif:\n  "
        + "\n  ".join(str(entry) for entry in skips)
    )


def test_quick_bar_stays_discrete_buttons_on_f7():
    source = _read_text("gridplayer/widgets/quick_bar.py")
    assert source is not None
    for banned in ("QSlider", "QAbstractSlider", "QDial", "QScrollBar"):
        assert banned not in source, f"Quick Bar must stay button-only; found {banned}"
    assert "QPushButton" in source

    actions = _read_text("gridplayer/params/actions.py")
    assert actions is not None
    assert '"Quick Bar"' in actions
    block = actions.split('"Quick Bar":', 1)[1].split("},", 1)[0]
    assert '"key": "F7"' in block
    assert '"func": "toggle_quick_bar"' in block


def test_portable_mode_never_falls_back_to_upstream_appdata():
    app_dir = _read_text("gridplayer/utils/app_dir.py")
    init_env = _read_text("gridplayer/main/init_app_env.py")
    settings = _read_text("gridplayer/settings.py")
    assert app_dir is not None
    assert init_env is not None
    assert settings is not None

    assert "if is_portable():" in app_dir
    portable_block = app_dir.split("if is_portable():", 1)[1].split(
        "app_dir = Path(QStandardPaths", 1
    )[0]
    assert "QStandardPaths" not in portable_block
    assert "PORTABLE_APP_DIR" in portable_block
    assert '_UPSTREAM_SETTINGS_DIR = "GridPlayer"' in app_dir
    assert "setApplicationName(__settings_name__)" in init_env
    assert 'get_app_data_dir() / "settings.ini"' in settings
    assert "GridPlayer-Alabaster" in (_read_text("gridplayer/version.py") or "")


def test_fork_identity_is_not_reverted_to_upstream():
    version = _read_text("gridplayer/version.py")
    init_env = _read_text("gridplayer/main/init_app_env.py")
    instance = _read_text("gridplayer/utils/single_instance.py")
    assert version is not None
    assert init_env is not None
    assert instance is not None

    assert '__settings_name__ = "GridPlayer-Alabaster"' in version
    assert '__instance_name__ = "gridplayer-alabaster-fileopen"' in version
    assert '__exe_name__ = "Alabaster"' in version
    assert "setApplicationName(__settings_name__)" in init_env
    assert "__instance_name__" in instance
    assert "gridplayer-fileopen" not in instance.replace(
        "gridplayer-alabaster-fileopen", ""
    )


def test_plugins_stay_off_until_enabled():
    settings = _read_text("gridplayer/settings.py")
    assert settings is not None
    assert '"plugins/subtitlecat": False' in settings
    assert '"plugins/subtitlecat_translate": False' in settings


def test_ci_still_runs_lint_and_pytest():
    workflow = _read_text(".github/workflows/test.yml")
    assert workflow is not None
    for command in (
        "ruff check .",
        "ruff format --check .",
        "rumdl check .",
        "pytest",
        "tests/test_repo_guardrails.py",
    ):
        assert command in workflow, f"CI test workflow no longer runs {command}"


def test_vendored_vlc_binding_is_present():
    path = ROOT / "gridplayer" / "vlc_player" / "vlc.py"
    assert path.is_file(), "vendored gridplayer/vlc_player/vlc.py is missing"


def main() -> int:
    """Run the scans without pytest, so the CI lint job needs no Qt."""

    checks = (
        test_no_bundled_third_party_tool_binaries,
        test_packaging_does_not_bundle_third_party_tools,
        test_no_personal_home_paths_in_tracked_files,
        test_personal_home_path_scanner_flags_real_names_and_allows_placeholders,
        test_skip_and_xfail_markers_match_the_audited_allowlist,
        test_unconditional_skip_markers_are_not_allowlisted,
        test_quick_bar_stays_discrete_buttons_on_f7,
        test_portable_mode_never_falls_back_to_upstream_appdata,
        test_fork_identity_is_not_reverted_to_upstream,
        test_plugins_stay_off_until_enabled,
        test_ci_still_runs_lint_and_pytest,
        test_vendored_vlc_binding_is_present,
    )
    for check in checks:
        check()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
