<p align="center">
  <img src="docs/images/alabaster-grid-hero.png" alt="GridPlayer Alabaster playing three videos side by side: an F-22, a rocket launch, and an M1 Abrams" width="960">
</p>

<p align="center">
  <img src="docs/images/alabaster-gridplayer.png" alt="GridPlayer Alabaster logo: a white cat on a marble pedestal in front of a wall of play buttons" width="240">
</p>

# GridPlayer Alabaster

Play many videos at once, side by side, on Windows. Each cell has its own
file, position, loop, and volume. The program is Python and PyQt5. Playback
is VLC (libVLC), and the Windows portable build bundles it.

**Current release: [v0.2beta_rc2](https://github.com/XDevMatt/alabaster-gridplayer/releases/tag/v0.2beta_rc2)**
(prerelease), a portable zip for Windows 10 and 11, 64-bit. It is based on
[GridPlayer](https://github.com/vzhd1701/gridplayer) 0.5.5 by vzhd1701. The
earlier candidate
[v0.2beta_rc1](https://github.com/XDevMatt/alabaster-gridplayer/releases/tag/v0.2beta_rc1)
remains available. The capture at the top shows three videos playing in
the grid. The emblem below it is the project logo.

## What Alabaster adds

Over upstream GridPlayer 0.5.5:

- New cells start muted. Mute is volume 0%, and volume moves in steps of 3%.
- A subtitle file dropped on a cell attaches to the video in that cell.
- `Shift+L` toggles Loop This File and back to the cell's previous When
  Finished action. `[` and `]` set the loop start and end.
- Rotate to fit is optional and off by default. An orientation filter can
  skip files whose shape does not match the cell.
- Pictures play as timed slides. Folders follow Files to play: all media,
  videos only, or images only.
- Per-cell settings are saved in the `.gpls` playlist.
- Its own settings folder (`GridPlayer-Alabaster`) and single-instance pipe,
  and the Windows program file `Alabaster.exe`, so it runs next to upstream
  GridPlayer.
- Portable builds bundle VLC. ffmpeg, yt-dlp, and Deno are optional installs
  (see [Optional tools](#optional-tools-not-bundled)).

Details are in [What Alabaster changes](#what-alabaster-changes). Recent work,
newest first, is in the [build log](docs/build-log.md).

## How it's built

XDevMatt plans and directs the work in plain text and by voice. Grok Build
cloud agents and Grok Bot do most of the implementation: code, tests, docs,
and the Windows portable build. XDevMatt reviews every merge. Upstream
GridPlayer remains vzhd1701's project.

**Why this exists.** I wanted a video wall player that did what I needed. The alternatives were either poor or paid, and vzhd1701's GridPlayer 0.5.5 was the first open-source one that worked well. Alabaster started as my way to add the features I was missing, and to learn by building on that work.

**Testing wanted.** This is a release candidate. The most useful things to try: (1) load a mix of videos, audio and pictures into one grid; (2) remap a few keys and mouse buttons in Shortcuts; (3) save and reopen a `.gpls` playlist. Report problems on the [issues page](https://github.com/XDevMatt/alabaster-gridplayer/issues) after checking [Known limitations](docs/KNOWN-LIMITATIONS.md).

## Credit and license

GridPlayer Alabaster is a modified version of
[GridPlayer](https://github.com/vzhd1701/gridplayer) 0.5.5 by vzhd1701.
Credit for GridPlayer, and for most of what this program does, goes to
vzhd1701. Alabaster changes are by XDevMatt.

- Licensed under the GNU General Public License version 3, the same as
  GridPlayer. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
- This is **not the official GridPlayer**. The GridPlayer name and logo belong
  to upstream; the Alabaster name and logo are this project's own.
- Alabaster is **not published on PyPI**. `pip install gridplayer` installs
  upstream GridPlayer.
- Report Alabaster problems in
  [this repository's issues](https://github.com/XDevMatt/alabaster-gridplayer/issues),
  not upstream.

## Windows only

Alabaster supports **Windows 10 and 11 (64-bit)** only. It does not provide or
support macOS or Linux builds, and it does not maintain translations. The
source still contains upstream's cross-platform code, and anyone may port it
under the GPL. If you need macOS, Linux packages or translations that are kept
up to date, use [upstream GridPlayer](https://github.com/vzhd1701/gridplayer).

## Documentation

The full documentation is in [`docs/`](docs/index.md) on `main`:

| Read | For |
| --- | --- |
| [Install on Windows](docs/install.md) | Portable zip (v0.2beta_rc2 prerelease), installer and Chocolatey (not published yet), optional tools. |
| [User guide](docs/USER-GUIDE.md) | Every feature, step by step, on one page. |
| [Topic pages](docs/user-guide/index.md) | One short page per feature. |
| [FAQ and troubleshooting](docs/faq.md) | Common questions and fixes. |
| [Keyboard and mouse shortcuts](docs/reference/keyboard-shortcuts.md) | Every default key, mouse action and unbound command. |
| [Settings](docs/reference/settings.md) | Every setting with default, range and tooltip. |
| [Configuration and files](docs/reference/configuration.md) | Data folder, command line, playlists, per-cell profiles. |
| [Plugins and streaming](docs/PLUGINS-AND-STREAMING.md) | yt-dlp, browser cookies, HLS/DASH, separate audio, SponsorBlock, SubtitleCat.com. |
| [Known limitations](docs/KNOWN-LIMITATIONS.md) | What does not work or is rough. |
| [Build log](docs/build-log.md) | Dated notes of recent work, newest first. |
| [Future features](docs/FUTURE.md) | What is planned but not built. |

## What Alabaster changes

Compared with GridPlayer 0.5.5 (and upstream's unreleased work that Alabaster
includes), Alabaster adds or changes:

- **Muted start and 3% volume steps.** New cells start muted at 0%, so a full
  grid does not play every soundtrack at once. Mute is volume 0%; the wheel,
  the volume commands and unmute move in steps of 3% (configurable).
- **Subtitle drag and drop.** Drop a subtitle file onto a cell to attach it.
- **Loops.** `[` and `]` set loop start and end; `Shift+L` toggles Loop This
  File and back to the cell's previous When finished action.
- **Rotate to fit** (optional, off by default): turn landscape videos in tall
  cells, and portrait videos in wide cells, to use more of the cell.
- **Other orientation filter**: skip files whose orientation does not match
  the cell (Skip it). An Ask mode exists but is not re-verified.
- **Per-cell profiles** saved in the playlist under stable cell ids.
- **Pictures as slides**, and **Files to play** (All media, Videos only,
  Images only) for folders and stepping; dropped folders follow it.
- **Keep** (`E`, single mode): copy the playing file to a `_keep` folder next
  to its folder, then play the next file.
- **Skip files open in other cells** during random play, on by default.
- **Browser cookies for yt-dlp**: read from your browser at request time;
  nothing is stored. The old cookie file is gone.
- **Streams with separate audio.** An HLS master playlist or DASH manifest whose video and audio share one manifest goes to VLC whole, with quality and audio-track menus. A plain (non-fragmented) MP4 video with its own M4A audio file plays in VLC with that file attached. Video whose audio is only available as a separate fragmented MP4 or WebM file (YouTube's DASH formats among them) is not supported; those qualities are not offered.
- **Opt-in plugin layer**, with an optional **SubtitleCat.com** search
  (off by default).
- **Shortcuts** entry on the right-click menu, and mouse side buttons that work
  even with click events disabled.
- **Security changes**: JSON single-instance pipe, no local stream relay
  listener, VLC options filtered (no servers, stream output or Lua).
- **Runs next to upstream GridPlayer** with its own settings folder
  (`%APPDATA%\vzhd1701\GridPlayer-Alabaster`) and its own single-instance pipe.

## Screenshots

These pictures are in `docs/images/`. Each file is in the repository.

| Picture | File | Alt text |
| --- | --- | --- |
| Grid capture | `alabaster-grid-hero.png` | GridPlayer Alabaster playing three videos side by side: an F-22, a rocket launch, and an M1 Abrams |
| Folder stepping diagram | `folder-navigation-small.jpg` (full size: `folder-navigation.jpg`) | Diagram of folder stepping: with Include Subfolders off, Next and Previous stay in the playing file's folder; with it on, the cell walks the root folder and its subfolders |
| Project logo | `alabaster-gridplayer.png` | GridPlayer Alabaster logo: a white cat on a marble pedestal in front of a wall of play buttons |

Three videos playing side by side in the grid:

<p align="center">
  <img src="docs/images/alabaster-grid-hero.png" alt="GridPlayer Alabaster playing three videos side by side: an F-22, a rocket launch, and an M1 Abrams" width="960">
</p>

How Next and Previous walk a folder tree. The
[user guide](docs/USER-GUIDE.md#6-moving-between-files-in-a-cell) and
[Folder navigation](docs/user-guide/navigation.md) show the same diagram;
click it for the full-size image.

<p align="center">
  <a href="docs/images/folder-navigation.jpg"><img src="docs/images/folder-navigation-small.jpg" alt="Diagram of folder stepping: with Include Subfolders off, Next and Previous stay in the playing file's folder; with it on, the cell walks the root folder and its subfolders" width="960"></a>
</p>

The [user guide](docs/USER-GUIDE.md) describes the features.

## Getting it

Download the portable zip, `GridPlayer-Alabaster-<commit>-win64-portable.zip`, from the
[v0.2beta_rc2 prerelease page](https://github.com/XDevMatt/alabaster-gridplayer/releases/tag/v0.2beta_rc2). It is a release candidate for Windows
10 and 11 (64-bit) and is not code-signed, so Windows SmartScreen may warn
before it runs. Extract it into a new folder of its own; it opens as
`GridPlayer-Alabaster-portable\Alabaster.exe` and does not touch an installed
upstream GridPlayer. See [Install on Windows](docs/install.md).

The installer and the Chocolatey package (`alabaster-gridplayer`) are not
released yet. To run from source instead:

```powershell
uv sync
.\.venv\Scripts\gridplayer.exe
```

You need [uv](https://docs.astral.sh/uv/) and 64-bit VLC 3.0 to run from
source. Packaged builds bundle VLC. See [Building from source](docs/building.md).

## Upgrading from upstream GridPlayer

Alabaster does not read or write GridPlayer's settings. The Windows program
file is `Alabaster.exe`, so it can run next to an installed GridPlayer.
Each app has its own single-instance channel.

The normal data folder is `%APPDATA%\vzhd1701\GridPlayer-Alabaster\`.
Upstream GridPlayer uses `%APPDATA%\vzhd1701\GridPlayer\`. Alabaster does
not copy GridPlayer's `settings.ini`.

The portable zip unpacks to `GridPlayer-Alabaster-portable`. Run
`Alabaster.exe` from that folder. While a `portable_data` folder sits next
to `Alabaster.exe`, settings, logs, screenshots and cache stay in that
folder and nothing is written to AppData. If `portable_data` is removed,
the portable build uses the normal Alabaster data folder instead.

Playlists are `.gpls` files. Alabaster can open a GridPlayer playlist; that
does not import GridPlayer's settings.

### Optional tools (not bundled)

Install and update these yourself:

| Tool | For | Install |
| --- | --- | --- |
| Deno | YouTube's JavaScript challenge (yt-dlp) | `winget install DenoLand.Deno` |
| yt-dlp | A yt-dlp you keep updated, instead of the built-in module | `winget install yt-dlp.yt-dlp` |
| ffmpeg / ffprobe | Planned separate-audio merging; nothing uses them yet | `winget install Gyan.FFmpeg` |

Or with Chocolatey: `choco install deno ffmpeg yt-dlp -y`.

## Quick start

1. Start Alabaster and drag videos or a folder onto the window. Each file gets
   a cell; a folder gets one cell that plays it as a list.
2. Point at a cell and click to play or pause it. Keys act on the cell under
   the mouse pointer.
3. Scroll up over a cell to hear it (new cells start muted).
4. `N` / `B` play the next / previous file in that cell's folder.
5. Double-click a cell for single mode. Right-click for every command, and
   **Shortcuts** to see or change keys.
6. `Ctrl+S` saves the grid as a `.gpls` playlist.

## Attributions

This software was built using

- **Python** by [Python Software Foundation](https://www.python.org/)
  - Licensed under *Python Software Foundation License*
- **Qt** by [Qt Project](https://www.qt.io/)
  - Licensed under *GPL 2.0, GPL 3.0, and LGPL 3.0*
- **VLC** by [VideoLAN](https://www.videolan.org/)
  - Licensed under *GPL 2.0 or later*
- **Deno** by [Deno authors](https://deno.land/)
  - Licensed under *MIT License*
  - Used by yt-dlp for YouTube JavaScript challenges

### Python packages

- **PyQt** by [Riverbank Computing](https://riverbankcomputing.com/)
  - Licensed under *Riverbank Commercial License and GPL v3*
- **python-vlc** by [Olivier Aubert](https://github.com/oaubert/python-vlc)
  - Licensed under *GPL 2.0 and LGPL 2.1*
- **pydantic** by [Samuel Colvin](https://github.com/samuelcolvin/pydantic)
  - Licensed under *MIT License*
- **streamlink** by [Christopher Rosell, Streamlink Team](https://github.com/streamlink/streamlink)
  - Licensed under *BSD-2-Clause License*
- **yt-dlp** by [Contributors](https://github.com/yt-dlp/yt-dlp)
  - Licensed under *Unlicense License*

### Graphics

- **Hack Font** by [Source Foundry](http://sourcefoundry.org/hack/)
  - Licensed under *MIT License*
- **Basic Icons** by [Icongeek26](https://www.flaticon.com/authors/icongeek26)
  - Licensed under *Flaticon License*
- **Suru Icons** by [Sam Hewitt](https://snwh.org/)
  - Licensed under *Creative Commons Attribution-Share Alike 4.0*
- **Clean App Download Buttons** by [Tony Thomas](https://medialoot.com/item/clean-app-download-buttons/)
  - Licensed under *MediaLoot License*
- **Flag Icons** by [Panayiotis Lipiridis](https://github.com/lipis/flag-icons)
  - Licensed under *MIT License*
- **Lucide Icons** by [Lucide Contributors](https://lucide.dev/)
  - Licensed under *ISC License*

### Data

- **SponsorBlock** by [Ajay Ramachandran and contributors](https://sponsor.ajay.app/)
  - Licensed under *CC BY-NC-SA 4.0*

## License

This software is licensed under the terms of the GNU General Public License
version 3 (GPLv3). The full text is in [LICENSE](LICENSE) and
[online](https://www.gnu.org/licenses/gpl-3.0.html).

GridPlayer Alabaster is a modified version of GridPlayer by vzhd1701.
Modifications are Copyright (C) 2026 XDevMatt and are licensed under the same
terms; see [NOTICE](NOTICE).
