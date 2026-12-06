"""What the Cell Settings panel edits: one row per per-cell option the cell
menus expose, one column per cell, and an [ALL] column that stages a value
for every cell at once.

No widgets here. A row reads a cell through the same attributes the menus'
ticks read, and writes it through the same setters the menus' actions call
(ACTIONS' "active" funcs), so the menu and the panel cannot disagree about
what an option does. Choices and their titles are read out of ACTIONS.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from gridplayer.params.actions import ACTIONS
from gridplayer.params.static import (
    AUDIO_DELAY_STEP_MS,
    MAX_AUDIO_DELAY_MS,
    MAX_LIST_FAIL_WAIT_SEC,
    MAX_RATE,
    MAX_SCALE,
    MAX_SLIDE_DURATION_SEC,
    MAX_SUBTITLE_DELAY_MS,
    MIN_AUDIO_DELAY_MS,
    MIN_RATE,
    MIN_SCALE,
    MIN_SUBTITLE_DELAY_MS,
    NO_CROP_RATIO,
    SUBTITLE_DELAY_STEP_MS,
)
from gridplayer.utils.qt import translate

logger = logging.getLogger(__name__)

# a value that stands for no single one: the cells differ ([ALL] column), or
# the cell has one that is none of the choices. Never written to a cell.
KEEP = object()

# aspect ratio "default": the video's own, or its list's
ASPECT_DEFAULT = "default"

_CHOICE = "choice"
_INT = "int"
_FLOAT = "float"


def _tr(text: str) -> str:
    return translate("Cell Settings", text)


@dataclass(frozen=True)
class Row:
    key: str
    group: str
    label: str
    kind: str
    get: Callable[[Any], Any]
    set: Callable[[Any, Any], None]
    # what a cell must be for the row to apply to it: see _NEEDS
    needs: str = "init"
    choices: tuple = ()
    lo: float = 0
    hi: float = 0
    step: float = 1
    decimals: int = 0
    suffix: str = ""


def _choices_from_actions(setter: str) -> tuple:
    """(title, value) of every action that calls this setter on the active
    cell with one value, in the menus' order."""

    found = []
    for action in ACTIONS.values():
        func = action.get("func")
        title = action.get("title")
        if not isinstance(func, tuple) or func[0] != "active":
            continue
        if not isinstance(title, str) or "%v" in title:
            continue

        # a view change goes through manual_view, which the synced views follow
        if len(func) == 4 and func[1] == "manual_view" and func[2] == setter:
            found.append((title.replace("&", ""), func[3]))
        elif len(func) == 3 and func[1] == setter:
            found.append((title.replace("&", ""), func[2]))
    return tuple(found)


def _on_off() -> tuple:
    return ((_tr("On"), True), (_tr("Off"), False))


def _aspect_get(block):
    ratio = block.video_params.aspect_ratio
    return ASPECT_DEFAULT if ratio in ("", "own") else ratio


def _aspect_set(block, value):
    if value == ASPECT_DEFAULT:
        block.view.set_aspect_ratio_own()
    else:
        block.view.set_aspect_ratio(value)


def _crop_get(block):
    params = block.video_params
    if any(params.crop):
        return KEEP
    if params.crop_ratio in ("", NO_CROP_RATIO):
        return NO_CROP_RATIO
    return params.crop_ratio


def _crop_set(block, value):
    if value == NO_CROP_RATIO:
        block.view.crop_off()
    else:
        block.view.set_crop_ratio(value)


def _rate_set(block, value):
    # as the Faster and Slower keys: cells whose speeds are synced follow
    block.set_rate(value)
    if block.is_video_initialized and not block.is_live:
        block.sync_rate.emit(value)


def _param(name: str) -> Callable[[Any], Any]:
    return lambda block: getattr(block.video_params, name)


def _build_rows() -> tuple:
    playback = _tr("Playback")
    audio = _tr("Audio")
    video = _tr("Video")
    subtitles = _tr("Subtitles")
    stream = _tr("Stream")

    def choice(key, group, label, getter, setter, choices, needs="init"):
        return Row(key, group, label, _CHOICE, getter, setter, needs, tuple(choices))

    def number(key, group, label, kind, getter, setter, lo, hi, step, **kw):
        return Row(
            key, group, label, kind, getter, setter, kw.pop("needs", "init"),
            lo=lo, hi=hi, step=step, **kw,
        )  # fmt: skip

    return (
        choice(
            "end_action", playback, _tr("When finished"), _param("end_action"),
            lambda b, v: b.set_end_action(v),
            _choices_from_actions("set_end_action"),
        ),
        number(
            "rate", playback, _tr("Speed"), _FLOAT, _param("rate"), _rate_set,
            MIN_RATE, MAX_RATE, 0.05, decimals=2, suffix="x", needs="seekable",
        ),
        choice(
            "media_kind", playback, _tr("Files to play"), _param("media_kind"),
            lambda b, v: b.set_media_kind(v),
            _choices_from_actions("set_media_kind"), needs="local",
        ),
        choice(
            "is_dir_recursive", playback, _tr("Include subfolders"),
            _param("is_dir_recursive"),
            lambda b, v: b.navigation.set_dir_recursive(v), _on_off(),
            needs="local",
        ),
        number(
            "slide_duration_sec", playback, _tr("Slide duration"), _INT,
            _param("slide_duration_sec"),
            lambda b, v: b.set_slide_duration(v),
            1, MAX_SLIDE_DURATION_SEC, 1, suffix=" s", needs="local",
        ),
        choice(
            "aspect_filter", playback, _tr("Other orientation"),
            lambda b: b.aspect_filter,
            lambda b, v: b.set_aspect_filter(v),
            _choices_from_actions("set_aspect_filter"), needs="local",
        ),
        choice(
            "list_end_action", playback, _tr("At the end of the list"),
            _param("list_end_action"),
            lambda b, v: b.navigation.set_list_end_action(v),
            _choices_from_actions("navigation.set_list_end_action"),
        ),
        choice(
            "list_fail_action", playback, _tr("When video fails"),
            _param("list_fail_action"),
            lambda b, v: b.recovery.set_fail_action(v),
            _choices_from_actions("recovery.set_fail_action"),
        ),
        number(
            "list_fail_wait", playback, _tr("Next after failure"), _INT,
            _param("list_fail_wait_sec"),
            lambda b, v: b.recovery.set_fail_wait(v),
            0, MAX_LIST_FAIL_WAIT_SEC, 1, suffix=" s",
        ),
        choice(
            "is_start_random", playback, _tr("Random loop start"),
            _param("is_start_random"),
            lambda b, v: b.loop.set_random(v), _on_off(),
        ),
        number(
            "volume", audio, _tr("Volume"), _INT,
            lambda b: round(b.video_params.volume * 100),
            lambda b, v: b.audio.set_volume(v / 100),
            0, 100, 5, suffix=" %",
        ),
        choice(
            "audio_channel_mode", audio, _tr("Audio mode"),
            _param("audio_channel_mode"),
            lambda b, v: b.audio.set_channel_mode(v),
            _choices_from_actions("audio.set_channel_mode"), needs="audio",
        ),
        number(
            "audio_delay_ms", audio, _tr("Audio delay"), _INT,
            _param("audio_delay_ms"),
            lambda b, v: b.audio.set_delay(v),
            MIN_AUDIO_DELAY_MS, MAX_AUDIO_DELAY_MS, AUDIO_DELAY_STEP_MS,
            suffix=" ms", needs="audio",
        ),
        number(
            "scale", video, _tr("Zoom"), _FLOAT, _param("scale"),
            lambda b, v: b.manual_view("view.set_scale", v),
            MIN_SCALE, MAX_SCALE, 0.1, decimals=2, suffix="x", needs="video",
        ),
        choice(
            "is_zoom_to_cursor", video, _tr("Zoom to cursor"),
            _param("is_zoom_to_cursor"),
            lambda b, v: b.view.set_zoom_to_cursor(v), _on_off(),
        ),
        choice(
            "cell_view_mode", video, _tr("View mode"), _param("cell_view_mode"),
            lambda b, v: b.view.set_cell_view_mode(v),
            _choices_from_actions("view.set_cell_view_mode"), needs="video",
        ),
        choice(
            "aspect_ratio", video, _tr("Aspect ratio"), _aspect_get, _aspect_set,
            (
                (_tr("Default"), ASPECT_DEFAULT),
                *_choices_from_actions("view.set_aspect_ratio"),
            ),
            needs="video",
        ),
        choice(
            "crop_ratio", video, _tr("Crop"), _crop_get, _crop_set,
            (
                (_tr("Off"), NO_CROP_RATIO),
                *_choices_from_actions("view.set_crop_ratio"),
            ),
            needs="video",
        ),
        choice(
            "transform", video, _tr("Transform"), _param("transform"),
            lambda b, v: b.set_transform(v),
            _choices_from_actions("set_transform"), needs="video",
        ),
        choice(
            "anchor", video, _tr("Position"), _param("anchor"),
            lambda b, v: b.manual_view("view.set_anchor", v),
            _choices_from_actions("view.set_anchor"), needs="video",
        ),
        choice(
            "is_shift_past_edges", video, _tr("Move past edges"),
            _param("is_shift_past_edges"),
            lambda b, v: b.view.set_shift_past_edges(v), _on_off(), needs="video",
        ),
        choice(
            "deinterlace", video, _tr("Deinterlace"), _param("deinterlace"),
            lambda b, v: b.set_deinterlace(v),
            _choices_from_actions("set_deinterlace"), needs="video",
        ),
        choice(
            "deinterlace_mode", video, _tr("Deinterlace mode"),
            _param("deinterlace_mode"),
            lambda b, v: b.set_deinterlace_mode(v),
            _choices_from_actions("set_deinterlace_mode"), needs="video",
        ),
        number(
            "subtitle_delay_ms", subtitles, _tr("Subtitle delay"), _INT,
            _param("subtitle_delay_ms"),
            lambda b, v: b.subtitles.set_delay(v),
            MIN_SUBTITLE_DELAY_MS, MAX_SUBTITLE_DELAY_MS, SUBTITLE_DELAY_STEP_MS,
            suffix=" ms",
        ),
        number(
            "auto_reload_timer_min", stream, _tr("Auto reload (minutes)"), _INT,
            _param("auto_reload_timer_min"),
            lambda b, v: b.stream.set_reload_timer(v),
            0, 1000, 1, needs="live",
        ),
    )  # fmt: skip


_ROWS: tuple | None = None


def rows() -> tuple:
    """Built on first use: the titles are translated, so not at import."""

    global _ROWS
    if _ROWS is None:
        _ROWS = _build_rows()
    return _ROWS


def _is_live(block) -> bool:
    return bool(getattr(block, "is_live", False))


# what each kind of row needs of a cell: a cell that is loading, failed, or
# of the wrong sort (a live stream has no speed, a picture no sound) is left
# out of the row, as the menu leaves the action out for it
_NEEDS = {
    "init": lambda b: b.is_video_initialized,
    "local": lambda b: b.is_video_initialized and b.is_local_file,
    "audio": lambda b: b.is_video_initialized and bool(b.audio.tracks),
    "video": lambda b: b.is_video_initialized and bool(b.video_tracks),
    "seekable": lambda b: b.is_video_initialized and not _is_live(b),
    "live": lambda b: b.is_video_initialized and _is_live(b),
}


def row_applies(row: Row, block) -> bool:
    try:
        return bool(_NEEDS[row.needs](block))
    except Exception:
        return False


def _same(a, b) -> bool:
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) < 1e-6
        except (TypeError, ValueError):
            return False
    return a == b


class CellSettingsModel:
    """The values the panel shows and what has been staged against them.

    Nothing reaches a cell until apply(), and only what differs from what
    the cell had does.
    """

    def __init__(self, blocks):
        self.blocks = list(blocks)
        self.rows = rows()
        self._shown: dict[tuple[int, str], Any] = {}
        self._staged: dict[tuple[int, str], Any] = {}
        self._read()

    def _read(self):
        self._shown.clear()
        self._staged.clear()

        for idx, block in enumerate(self.blocks):
            for row in self.rows:
                if not row_applies(row, block):
                    continue
                try:
                    value = row.get(block)
                except Exception:
                    value = KEEP
                self._shown[(idx, row.key)] = value
                self._staged[(idx, row.key)] = value

    def applies(self, idx: int, key: str) -> bool:
        return (idx, key) in self._shown

    def value(self, idx: int, key: str):
        return self._staged[(idx, key)]

    def set_cell(self, idx: int, key: str, value) -> None:
        if value is KEEP or not self.applies(idx, key):
            return
        self._staged[(idx, key)] = value

    def set_all(self, key: str, value) -> None:
        for idx in range(len(self.blocks)):
            self.set_cell(idx, key, value)

    def all_value(self, key: str):
        """What every cell shows for the row, KEEP where they differ."""

        values = [
            self._staged[(i, key)] for i in range(len(self.blocks))
            if self.applies(i, key)
        ]  # fmt: skip
        if not values or any(not _same(v, values[0]) for v in values[1:]):
            return KEEP
        return values[0]

    def pending(self) -> list[tuple[int, Row, Any]]:
        by_key = {row.key: row for row in self.rows}
        out = []
        for (idx, key), value in self._staged.items():
            if value is KEEP or _same(value, self._shown[(idx, key)]):
                continue
            out.append((idx, by_key[key], value))
        return out

    def apply(self) -> int:
        """Write what was staged, through the cells' own setters. A cell
        that no longer takes one is skipped; the rest still go. Returns how
        many were written."""

        written = 0
        for idx, row, value in self.pending():
            block = self.blocks[idx]
            try:
                if block.video_params is None or getattr(block, "is_closing", False):
                    continue
                row.set(block, value)
                written += 1
            except Exception:
                logger.exception("Cell Settings: %s on cell %d failed", row.key, idx)

        self._read()
        return written
