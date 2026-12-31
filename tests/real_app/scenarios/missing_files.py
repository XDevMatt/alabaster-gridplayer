"""Opening a playlist with missing files: one summary, found files play."""

import json


def scenario(d):
    found = d.media.clips[0]
    gone = d.out / "gone.mp4"
    playlist = d.out / "partial.gpls"
    playlist.write_text(
        json.dumps(
            {
                "format": "gridplayer-playlist",
                "version": 1,
                "videos": [{"uri": str(found)}, {"uri": str(gone)}],
            }
        ),
        encoding="utf-8",
    )

    seen = {}

    def inspect(window):
        text = window.listed_text() if hasattr(window, "listed_text") else ""
        seen["text"] = text
        seen["title"] = window.windowTitle()
        d.check("the summary names the missing file", str(gone) in text, text)
        d.check("the summary does not invent another path", str(found) not in text)

    d.through_modal(lambda: d.open(playlist), "missing_files", inspect)
    d.check("one summary was shown", seen.get("title") == "Missing files", seen)

    block = d.wait_for_cell(found.name)
    d.check("the file that was found plays", block.is_playable)
