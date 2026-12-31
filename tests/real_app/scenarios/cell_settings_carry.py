"""View mode and the other cell settings stay when a cell goes on to the
next file, including when that happens by itself at the end of the file.
A saved playlist restores those values, and a new cell still starts from
the defaults. N is Play Next File. Replacing a file into the cell keeps
the cell's view mode."""

from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest

from gridplayer.models.playlist import Playlist
from gridplayer.models.video import Video
from gridplayer.params.actions import ACTIONS
from gridplayer.params.static import VideoCellViewMode, VideoEndAction
from gridplayer.utils.drop_zone import DropZone


def _mode(cell):
    driver = cell.video_driver
    frame = None if driver is None else getattr(driver, "_view", None)
    return {
        "uri": Path(cell.video_params.uri).name,
        "params": cell.video_params.cell_view_mode,
        "frame": None if frame is None else frame.cell_view_mode,
        "rate": cell.video_params.rate,
        "scale": cell.video_params.scale,
        "muted": cell.video_params.is_muted,
        "aspect": cell.video_params.aspect_ratio,
        "id": str(cell.video_params.id),
    }


def scenario(d):
    d.open(d.media.folder)
    cell = d.wait_for_cell("a.mp4")
    d.check(
        "a new cell starts in Fill",
        cell.video_params.cell_view_mode == VideoCellViewMode.FILL,
        _mode(cell),
    )
    d.check(
        "a folder cell goes on to the next file",
        cell.video_params.end_action == VideoEndAction.NEXT_FILE,
        _mode(cell),
    )

    cell_id = cell.video_params.id
    d.act(cell, "View Mode Fit [ALL]")
    d.act(cell, "Aspect Ratio 4:3")
    cell.view.set_scale(1.3, is_silent=True)
    cell.set_rate(1.25, is_silent=True)
    d.act(cell, "Audio Volume - Increase")
    d.check(
        "Fit is on the cell", cell.video_params.cell_view_mode == VideoCellViewMode.FIT
    )
    d.check(
        "Fit is on the picture",
        cell.video_driver._view.cell_view_mode == VideoCellViewMode.FIT,
    )

    d.check("N is Play Next File", "N" in ACTIONS["Play Next File"]["keys"])
    d.ctx.active_block = cell
    d.player.setFocus()
    QTest.keyClick(d.player, Qt.Key_N)
    d.pump(0.3)
    d.wait_until(lambda: Path(cell.video_params.uri).name == "b.mp4", "N goes to b")
    d.wait_until(lambda: cell.is_playable, "b plays")
    after_next = _mode(cell)
    d.check(
        "Fit survives Next", after_next["params"] == VideoCellViewMode.FIT, after_next
    )
    d.check(
        "Fit stays on the picture after Next",
        after_next["frame"] == VideoCellViewMode.FIT,
        after_next,
    )
    d.check("the cell id stays", cell.video_params.id == cell_id, after_next)
    d.check("speed survives Next", cell.video_params.rate == 1.25, after_next)
    d.check("zoom survives Next", cell.video_params.scale == 1.3, after_next)
    d.check("aspect survives Next", cell.video_params.aspect_ratio == "4:3", after_next)
    d.check("unmute survives Next", cell.video_params.is_muted is False, after_next)

    d.ctx.commands.layout_drop(
        [Video(uri=d.media.clips[0])],
        None,
        cell,
        DropZone.CENTER,
        True,
    )
    d.wait_until(
        lambda: Path(cell.video_params.uri).name == "a.mp4" and cell.is_playable,
        "the replaced file plays",
    )
    after_replace = _mode(cell)
    d.check(
        "Fit survives a file opened into the cell",
        after_replace["params"] == VideoCellViewMode.FIT,
        after_replace,
    )
    d.check(
        "Fit stays on the picture after the replace",
        after_replace["frame"] == VideoCellViewMode.FIT,
        after_replace,
    )
    d.check("the cell id stays after the replace", cell.video_params.id == cell_id)
    d.check("speed survives the replace", cell.video_params.rate == 1.25, after_replace)

    # back onto the folder list so the rest of the run can go on from c
    d.act(cell, "Play Next File")
    d.wait_until(
        lambda: Path(cell.video_params.uri).name == "b.mp4", "next after replace"
    )
    d.wait_until(lambda: cell.is_playable, "b plays again")

    length = cell.video_driver.length
    cell.seek(max(0, length - 700))
    d.wait_until(
        lambda: Path(cell.video_params.uri).name == "c.mp4",
        "the file ends and c starts",
        timeout=15,
    )
    d.wait_until(lambda: cell.is_playable, "c plays")
    after_auto = _mode(cell)
    d.check(
        "Fit survives auto-advance",
        after_auto["params"] == VideoCellViewMode.FIT,
        after_auto,
    )
    d.check(
        "Fit stays on the picture after auto-advance",
        after_auto["frame"] == VideoCellViewMode.FIT,
        after_auto,
    )
    d.check("speed survives auto-advance", cell.video_params.rate == 1.25, after_auto)

    playlist_path = Path(d.out) / "carry.gpls"
    videos = [c.video_params.model_copy() for c in d.cells]
    Playlist(videos=videos, lists=list(d.ctx.lists.lists())).save(playlist_path)
    parsed = Playlist.read(playlist_path)
    d.check(
        "the playlist stores Fit",
        parsed.videos[0].cell_view_mode == VideoCellViewMode.FIT,
        parsed.videos[0].cell_view_mode,
    )
    d.check("the playlist stores the cell id", parsed.videos[0].id == cell_id)

    d.player.process_arguments([str(playlist_path)])
    d.wait_until(
        lambda: (
            d.cells
            and d.cells[0].is_playable
            and d.cells[0].video_params.cell_view_mode == VideoCellViewMode.FIT
        ),
        "the playlist opens on Fit",
        timeout=20,
    )
    restored = d.cells[0]
    d.check(
        "loaded cell keeps its id", restored.video_params.id == cell_id, _mode(restored)
    )
    d.check(
        "loaded picture is Fit",
        restored.video_driver._view.cell_view_mode == VideoCellViewMode.FIT,
        _mode(restored),
    )

    before = Path(restored.video_params.uri).name
    d.act(restored, "Play Next File")
    d.wait_until(
        lambda: Path(restored.video_params.uri).name != before,
        "the loaded cell goes on",
    )
    d.wait_until(lambda: restored.is_playable, "the next file plays")
    after_load = _mode(restored)
    d.check(
        "Fit survives Next after the playlist is opened",
        after_load["params"] == VideoCellViewMode.FIT,
        after_load,
    )
    d.check(
        "Fit stays on the picture after load and Next",
        after_load["frame"] == VideoCellViewMode.FIT,
        after_load,
    )

    d.player.process_arguments([str(d.media.clips[0])])
    d.wait_until(lambda: len(d.cells) == 2, "a new cell is added")
    fresh = next(c for c in d.cells if c.video_params.id != cell_id)
    d.wait_until(lambda: fresh.is_playable, "the new cell plays")
    d.check(
        "the new cell starts from the default Fill",
        fresh.video_params.cell_view_mode == VideoCellViewMode.FILL,
        _mode(fresh),
    )
    d.check(
        "the old cell is still Fit",
        restored.video_params.cell_view_mode == VideoCellViewMode.FIT,
        _mode(restored),
    )
