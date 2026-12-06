"""Subtitle files kept beside a video, or in folders the user named, to be
shown over it.

The same story as the audio files next to a video, and looked for the same
way: nothing in the container knows they exist, and the name is all that
ties them to it. What differs is how many there are. A dubbed film arrives
with one audio file per language, but a subtitled one can arrive with a
dozen, so the language a file is named for is worth reading off the name --
"Movie.en.srt" is English whatever is inside it.

Looking is cheap: a directory listing, capped, never once per frame. A file
is auto-attached only when its name is the video's, or the video's plus a
language suffix. Anything else is left for the user to add by hand.
"""

from __future__ import annotations

import logging
from pathlib import Path

from gridplayer.params.extensions import SUPPORTED_SUBTITLE_EXT
from gridplayer.utils.track_language import language_name, normalize

_log = logging.getLogger(__name__)

# A subtitled release can carry one file per language, which is a longer
# list than a folder of audio dubs ever runs to, so this sits higher than
# the audio side's. Still a limit: a video dropped into a folder of loose
# text files must not come back offering all of it.
MAX_DISCOVERED = 24

# how many directory entries to look at across all search folders, so a
# huge Downloads tree cannot stall a video as it loads
MAX_FILES_CHECKED = 500

# what may stand between the video's name and whatever the subtitles add
SEPARATORS = frozenset(".-_ ")

# A VobSub pair is two files and one subtitle: the .idx carries the index
# and the timings, the .sub the pictures, and VLC has to be handed the .idx.
# Offering both would put a row in the menu that shows nothing.
INDEX_EXT = "idx"
INDEXED_EXT = "sub"

# language tags treated as English when picking among same-name sidecars
_ENGLISH_TAGS = frozenset({"en", "eng", "english"})

# when several exact stems exist, prefer these extensions
_EXT_PREFERENCE = ("srt", "ass", "ssa", "vtt", "sub", "idx")


def discover_subtitle_files(
    video_path: Path,
    search_folders: list[Path | str] | None = None,
    *,
    max_files_checked: int = MAX_FILES_CHECKED,
) -> list[Path]:
    """The subtitle files named after this video, in the order they are offered.

    The video's own folder is searched first, then each configured folder,
    then one level of subfolders in those. The order is stable: directories
    in the order given, files in each by name.
    """

    found: list[Path] = []
    seen: set[Path] = set()
    checked = 0

    for folder in _search_directories(video_path, search_folders or ()):
        if len(found) >= MAX_DISCOVERED or checked >= max_files_checked:
            break
        more, checked = _discover_in_folder(
            video_path,
            folder,
            seen,
            checked,
            max_files_checked,
            leftover=MAX_DISCOVERED - len(found),
        )
        found.extend(more)

    return found


def _search_directories(
    video_path: Path, search_folders: list[Path | str]
) -> list[Path]:
    """The video's folder, then each extra folder, then one level beneath."""

    directories: list[Path] = []
    seen: set[Path] = set()

    def add(path: Path) -> None:
        try:
            resolved = path.resolve()
        except OSError:
            return
        if not resolved.is_dir() or resolved in seen:
            return
        seen.add(resolved)
        directories.append(resolved)

    add(video_path.parent)

    for raw in search_folders:
        folder = Path(raw)
        add(folder)
        try:
            children = sorted(folder.iterdir(), key=lambda p: p.name.casefold())
        except OSError:
            continue
        for child in children:
            if child.is_dir():
                add(child)

    return directories


def _discover_in_folder(
    video_path: Path,
    folder: Path,
    seen: set[Path],
    checked: int,
    max_files_checked: int,
    leftover: int,
) -> tuple[list[Path], int]:
    try:
        siblings = sorted(folder.iterdir(), key=lambda p: p.name.casefold())
    except OSError as exc:
        _log.debug(f"Cannot look in {folder}: {exc}")
        return [], checked

    video_name = video_path.name.casefold()
    found: list[Path] = []
    stems_with_index = {
        sibling.stem.casefold()
        for sibling in siblings
        if sibling.suffix[1:].casefold() == INDEX_EXT
    }

    for sibling in siblings:
        if checked >= max_files_checked or len(found) >= leftover:
            break
        checked += 1

        if sibling.name.casefold() == video_name:
            continue

        extension = sibling.suffix[1:].casefold()
        if extension not in SUPPORTED_SUBTITLE_EXT:
            continue

        if extension == INDEXED_EXT and sibling.stem.casefold() in stems_with_index:
            continue

        if not _is_named_after(sibling, video_path):
            continue

        if not sibling.is_file():
            continue

        try:
            identity = sibling.resolve()
        except OSError:
            identity = sibling
        if identity in seen:
            continue
        seen.add(identity)
        found.append(sibling)

    return found, checked


def subtitle_file_label(subtitle_path: Path, video_path: Path | None = None) -> str:
    """What to call this file in a menu.

    The name it has, unless the video's own name is the front of it and a
    language is what was added: "Movie.en.srt" beside "Movie.mkv" reads as
    "English", which is the thing actually worth telling apart in a list of
    a dozen files that begin the same way.
    """

    tag = subtitle_language_tag(subtitle_path, video_path)

    if tag is None:
        return subtitle_path.name

    return language_name(tag) or subtitle_path.name


def subtitle_language_tag(
    subtitle_path: Path, video_path: Path | None = None
) -> str | None:
    """The language this file's name claims, where it claims one.

    Only what was added to the video's own name is read, and only when it
    names a language on its own. "Movie.forced.srt" claims nothing, and
    saying so beats offering the viewer a language called Forced.
    """

    if video_path is None:
        return None

    video_stem = video_path.stem.casefold()
    subtitle_stem = subtitle_path.stem.casefold()

    if not subtitle_stem.startswith(video_stem):
        return None

    added = subtitle_stem[len(video_stem) :].strip("".join(SEPARATORS))

    if not added:
        return None

    # "en", "eng", and "en.forced" all lead with the language, where there
    # is one at all
    for part in added.replace("_", ".").replace("-", ".").split("."):
        if normalize(part) is not None and language_name(part) is not None:
            return part

    return None


def _is_named_after(subtitle_path: Path, video_path: Path) -> bool:
    """Whether this file was named after the video, rather than merely near it.

    "Movie.mkv" is answered by "Movie.srt" and by "Movie.en.srt", since what
    a subtitle track adds it adds to the end. "Movies Vol 2.srt" answers
    nothing: a name that only begins the same way is a different name.
    """

    video_stem = video_path.stem.casefold()
    subtitle_stem = subtitle_path.stem.casefold()

    if subtitle_stem == video_stem:
        return True

    if not subtitle_stem.startswith(video_stem):
        return False

    return subtitle_stem[len(video_stem)] in SEPARATORS


def matching_dropped_subtitles(video_uri, subtitle_paths) -> list[Path]:
    """Subtitle files dropped with a video that share its file name.

    Movie.mp4 takes Movie.srt and Movie.en.srt, not Other.srt.
    """

    try:
        stem = Path(video_uri).stem.lower()
    except (TypeError, ValueError):
        return []

    if not stem:
        return []

    return [
        path
        for path in subtitle_paths
        if path.stem.lower() == stem or path.stem.lower().startswith(stem + ".")
    ]


def prefer_sidecar(video_path: Path, candidates: list[Path]) -> Path | None:
    """The sidecar to auto-attach: exact name first, then a single English file.

    Several non-English (or several close English) files are left alone.
    """

    if not candidates:
        return None

    exact = [
        path
        for path in candidates
        if path.stem.casefold() == video_path.stem.casefold()
    ]
    if exact:
        return _prefer_extension(exact)

    english = [
        path
        for path in candidates
        if _is_english_tag(subtitle_language_tag(path, video_path))
    ]
    if len(english) == 1:
        return english[0]
    if len(english) > 1:
        # the same language written two ways (Movie.en.srt and Movie.eng.srt)
        # is still one choice; pick the shorter, stabler name
        return min(english, key=lambda p: (len(p.name), p.name.casefold()))

    if len(candidates) == 1:
        return candidates[0]

    _log.info(
        "Subtitle auto-attach skipped for %s: several language-suffixed files, "
        "no single English winner. Candidates: %s",
        video_path.name,
        ", ".join(path.name for path in candidates[:8]),
    )
    return None


def _is_english_tag(tag: str | None) -> bool:
    if tag is None:
        return False
    folded = tag.casefold()
    return folded in _ENGLISH_TAGS or normalize(tag) in {"en", "eng"}


def _prefer_extension(candidates: list[Path]) -> Path:
    def rank(path: Path) -> tuple[int, str]:
        ext = path.suffix[1:].casefold()
        try:
            index = _EXT_PREFERENCE.index(ext)
        except ValueError:
            index = len(_EXT_PREFERENCE)
        return (index, path.name.casefold())

    return min(candidates, key=rank)


def pick_auto_subtitle(
    video_path: Path,
    search_folders: list[Path | str] | None = None,
    *,
    max_files_checked: int = MAX_FILES_CHECKED,
) -> Path | None:
    """The subtitle to attach as the video loads, or None.

    Only an exact base name, or that name plus a language suffix, is taken.
    Several language files with no single English winner are left alone.
    """

    try:
        if not video_path.is_file():
            return None
    except OSError:
        return None

    named = discover_subtitle_files(
        video_path, search_folders, max_files_checked=max_files_checked
    )
    return prefer_sidecar(video_path, named)


def apply_auto_subtitles(video):
    """Attach a clear sidecar to a newly opened video that has none yet.

    Playlists that already name a subtitle file are left alone. A later
    reload after the user removes subtitles does not go through here.
    """

    if getattr(video, "external_subtitles", None):
        return video

    uri = getattr(video, "uri", None)
    if not isinstance(uri, Path):
        return video

    try:
        folders = _configured_search_folders()
    except Exception:
        folders = []

    picked = pick_auto_subtitle(uri, folders)
    if picked is None:
        return video

    from gridplayer.models.subtitle_selection import SubtitleExternal
    from gridplayer.utils.subtitle_encoding_detect import detect_subtitle_encoding

    video.external_subtitles = [picked]
    video.subtitle_selection = SubtitleExternal(file=picked)
    fallback = getattr(video, "subtitle_encoding", "UTF-8") or "UTF-8"
    video.subtitle_encoding = detect_subtitle_encoding(picked, fallback)
    return video


def _configured_search_folders() -> list[str]:
    from gridplayer.settings import Settings

    return list(Settings().get("subtitles/search_folders") or [])


_RENAME_MODIFIERS = frozenset({"forced", "sdh", "cc"})


def suggested_matching_name(video_path: Path, subtitle_path: Path) -> str | None:
    """The name this subtitle would have if named after the video, or None.

    Already-matching files (Movie.srt, Movie.en.srt) are left alone. A
    language tag at the end of the current name is kept: film.en.srt beside
    Show.mkv becomes Show.en.srt.
    """

    if _is_named_after(subtitle_path, video_path):
        return None

    suffix = language_suffix_for_rename(subtitle_path)
    name = (
        f"{video_path.stem}.{suffix}{subtitle_path.suffix}"
        if suffix
        else f"{video_path.stem}{subtitle_path.suffix}"
    )
    if name.casefold() == subtitle_path.name.casefold():
        return None
    return name


def language_suffix_for_rename(subtitle_path: Path) -> str | None:
    """A trailing language tag on a subtitle file name, if it has one."""

    parts = [part for part in _split_name_parts(subtitle_path.stem) if part]
    if len(parts) < 2:
        return None

    trailing: list[str] = []
    index = len(parts)
    while index > 1:
        part = parts[index - 1].casefold()
        if part in _RENAME_MODIFIERS:
            trailing.append(part)
            index -= 1
            continue
        if normalize(part) is not None and language_name(part) is not None:
            trailing.append(part)
            break
        break

    if not trailing or all(part in _RENAME_MODIFIERS for part in trailing):
        return None

    return ".".join(reversed(trailing))


def _split_name_parts(stem: str) -> list[str]:
    parts: list[str] = [""]
    for char in stem:
        if char in SEPARATORS:
            parts.append("")
        else:
            parts[-1] += char
    return parts


def unique_destination(directory: Path, filename: str) -> Path:
    """A path for this name that does not overwrite an existing file.

    Movie.srt stays Movie.srt when it is free; otherwise Movie-2.srt,
    Movie-3.srt, and so on.
    """

    candidate = directory / filename
    if not candidate.exists():
        return candidate

    stem = Path(filename).stem
    suffix = Path(filename).suffix
    number = 2
    while number <= 999:
        candidate = directory / f"{stem}-{number}{suffix}"
        if not candidate.exists():
            return candidate
        number += 1

    raise OSError(f"No free name for {filename} in {directory}")


def rename_subtitle_to_match_video(video_path: Path, subtitle_path: Path) -> Path:
    """Rename the subtitle in its folder to match the video, never overwriting.

    The same path is returned when the file already matches, or when there
    is no suggested name.
    """

    suggested = suggested_matching_name(video_path, subtitle_path)
    if suggested is None:
        return subtitle_path

    destination = unique_destination(subtitle_path.parent, suggested)
    return subtitle_path.rename(destination)
