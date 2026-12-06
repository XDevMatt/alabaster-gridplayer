"""Write version.txt into a portable folder, and the text it holds.

Every portable build should carry this file in the portable root so the
commit and what changed are visible without opening About. A later portable
upgrader that unpacks a new zip will already have the file from the build;
if it stages files itself, it should call write_version_txt on the new root.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

# what this build family changed; the build script can append more
DEFAULT_CHANGES = [
    "The Windows program file is Alabaster.exe, not upstream's GridPlayer.exe.",
    "DPI: per-monitor v2 in the exe manifest, so file pickers scale on every monitor and video fills its cell.",
    "Auto-attach a sidecar subtitle (same name, or a language suffix) when a video loads.",
    "Search extra subtitle folders (default: Downloads), including one subfolder level.",
    "Optional rename of a manually added subtitle so its name matches the video.",
    "UTF-8 / BOM check when opening a subtitle file, falling back to the chosen encoding.",
    "12-03: no more crash when a video is switched or closed while it is still opening (SP decoders).",
    "12-03: no more crash when a list changes after one of its cells was closed.",
    "12-03: a hang now leaves hang.log, a crash inside VLC or Qt leaves crash-native.log (next to gridplayer.log).",
    "12-03: clearer settings: Subtitle search folders moved to Player, Timeouts split, clearer labels and tooltips.",
]


def _pacific(when: datetime | None = None) -> datetime:
    """when (or now) in America/Los_Angeles, even when tzdata is missing."""

    try:
        from zoneinfo import ZoneInfo

        tz = ZoneInfo("America/Los_Angeles")
    except Exception:
        tz = None

    if when is None:
        moment = datetime.now(timezone.utc)
    elif when.tzinfo is None:
        moment = when.replace(tzinfo=timezone.utc)
    else:
        moment = when.astimezone(timezone.utc)

    if tz is not None:
        return moment.astimezone(tz)

    return moment.astimezone(_pacific_offset(moment))


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> datetime:
    first = datetime(year, month, 1, tzinfo=timezone.utc)
    # weekday: Monday=0 ... Sunday=6
    day = 1 + (weekday - first.weekday()) % 7 + 7 * (n - 1)
    return datetime(year, month, day, tzinfo=timezone.utc)


def _pacific_offset(utc: datetime) -> timezone:
    """US Pacific from UTC, with the civil DST rules (no tzdata needed).

    DST starts at 02:00 PST on the second Sunday of March (10:00 UTC)
    and ends at 02:00 PDT on the first Sunday of November (09:00 UTC).
    """

    year = utc.year
    start = _nth_weekday(year, 3, 6, 2).replace(hour=10)
    end = _nth_weekday(year, 11, 6, 1).replace(hour=9)
    if start <= utc < end:
        return timezone(timedelta(hours=-7), name="PDT")
    return timezone(timedelta(hours=-8), name="PST")


def version_txt_text(
    *,
    branch: str,
    commit: str,
    built_at: datetime | None = None,
    changes: list[str] | None = None,
) -> str:
    """The contents of version.txt: branch, full and short commit, date, changes."""

    when = _pacific(built_at)
    stamp = when.strftime("%Y-%m-%d %H:%M %Z") + " (America/Los_Angeles)"
    short = commit[:7] if commit else ""
    lines = [
        "GridPlayer Alabaster portable",
        "",
        f"Branch: {branch}",
        f"Commit: {commit}",
        f"Short:  {short}",
        f"Built:  {stamp}",
        "",
        "What changed",
    ]
    for item in changes if changes is not None else DEFAULT_CHANGES:
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines)


def write_version_txt(
    portable_root: Path,
    *,
    branch: str,
    commit: str,
    built_at: datetime | None = None,
    changes: list[str] | None = None,
) -> Path:
    """Write version.txt into the portable root and return its path."""

    path = Path(portable_root) / "version.txt"
    path.write_text(
        version_txt_text(
            branch=branch, commit=commit, built_at=built_at, changes=changes
        ),
        encoding="utf-8",
    )
    return path
