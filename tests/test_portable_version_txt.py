"""version.txt is written into the portable root with branch, commit, and date."""

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_version_txt():
    spec = importlib.util.spec_from_file_location(
        "portable_version_txt", ROOT / "scripts" / "windows" / "version_txt.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_version_txt_names_the_branch_commit_and_pacific_build_date(tmp_path):
    version_txt = _load_version_txt()
    # 12:15 UTC on 25 Nov 2026 is 04:15 PST
    built = datetime(2026, 11, 25, 12, 15, tzinfo=timezone.utc)
    path = version_txt.write_version_txt(
        tmp_path,
        branch="job/subs-fix",
        commit="0123456789abcdef0123456789abcdef01234567",
        built_at=built,
        changes=["Auto-attach sidecar subtitles."],
    )

    text = path.read_text(encoding="utf-8")

    assert path.name == "version.txt"
    assert "Branch: job/subs-fix" in text
    assert "Commit: 0123456789abcdef0123456789abcdef01234567" in text
    assert "Short:  0123456" in text
    assert "2026-11-25 04:15" in text
    assert "America/Los_Angeles" in text
    assert "Auto-attach sidecar subtitles." in text
    assert "C:\\Users\\" not in text
    assert "@" not in text
