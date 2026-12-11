# Build log

A dated log of work that is already in this repository. Newest first.
Add an entry when something lands; do not list plans.

## 2026-12-11 — security follow-up

Claude (Anthropic) did an independent read-only review of the security
pass, through GitHub read access. Claude provides QA assurance only and
contributes no code directly. The findings from that read are Claude's.
The code changes that followed are in the security-review branch: remote
shares dropped from playlists and lists, the Windows instance pipe checked
against this user's SID, one read deadline per pipe client, stream-probe
redirects kept on http, short VLC interface flags dropped, the locked
brotli installed by the Windows build, hashes on the VLC zip, PyInstaller,
and gitleaks, `SECURITY.md`, and a 512 MB cap on `Playlist.read`.

## 2026-12-07 — release label, and two real-app scenarios

- About, `--version`, and the startup log read `version` from
  `gridplayer/BUILD.json`. That field is `0.2beta_rc2`, the current
  prerelease. A portable build copies that label into the zip's
  `BUILD.json`, next to the dependency versions.
- `tests/real_app/scenarios/tracks.py` treats `feature.de.srt` as found when
  open has already attached it. A video with one sidecar subtitle is attached
  on open (`apply_auto_subtitles`).
- `tests/real_app/scenarios/subtitle_drop.py` answers No to the rename
  question. A dropped subtitle whose name does not match the video asks
  before it is renamed.

The current prerelease is
[v0.2beta_rc2](https://github.com/XDevMatt/alabaster-gridplayer/releases/tag/v0.2beta_rc2).
The release label the program shows is the `version` field of
`gridplayer/BUILD.json`.

## 2026-12-06 — v0.2beta_rc2 on main

[Pull request #5](https://github.com/XDevMatt/alabaster-gridplayer/pull/5)
merged the December work onto `main` and pointed the docs at the
[v0.2beta_rc2](https://github.com/XDevMatt/alabaster-gridplayer/releases/tag/v0.2beta_rc2)
portable zip. [v0.2beta_rc1](https://github.com/XDevMatt/alabaster-gridplayer/releases/tag/v0.2beta_rc1)
stays available. The Windows program file in that line of work is
`Alabaster.exe`.

In that pull request:

- `c40213e` (2026-12-05): the program file is `Alabaster.exe`, so it does not
  share a name with upstream GridPlayer's `GridPlayer.exe`.
- `50c6d85` (2026-12-05): per-monitor DPI v2 in the executable manifest, so
  file dialogs scale on every monitor and video fills its cell.
- `77fb4d0` (2026-12-06): docs use `%APPDATA%` and `%LOCALAPPDATA%` instead of
  a user-folder path, and the portable `BUILD.json` no longer records an
  editable checkout location.
- `3c0845a` (2026-12-06): the tests and docs from `50c6d85` pass ruff and rumdl.

[Pull request #4](https://github.com/XDevMatt/alabaster-gridplayer/pull/4)
(`01bf6d3`, merged the same day) points `CONTRIBUTING` and the issue templates
at this repository and says that Grok Build and Grok Bot do the day-to-day
implementation.

GitHub Actions on pull request #5
([run 47628890516](https://github.com/XDevMatt/alabaster-gridplayer/actions/runs/47628890516)):
lint passed, and the unit tests passed on Python 3.10 and 3.14. The `real-app`
job failed two scenarios. `subtitle_drop` was still running when the 300 second
limit expired, after the log line that the clip's own subtitles were listed.
`tracks` stopped at "gave up after 20s waiting until German is found." The same
`real-app` job had passed on
[pull request #2](https://github.com/XDevMatt/alabaster-gridplayer/pull/2)
(2026-11-17,
[run 44174568887](https://github.com/XDevMatt/alabaster-gridplayer/actions/runs/44174568887)).

## 2026-12-03 — crashes, hangs, and the cell settings table

These commits are on `main` through pull request #5. Each one is by XDevMatt.

- `7226ceb`: the two crashes from the 12-01 and 12-02 logs are stopped. A hang
  leaves `hang.log`. A crash inside VLC or Qt leaves `crash-native.log`.
- `981d01e`: video drivers are released without blocking the screen thread.
- `25b483a`: Cell Settings is one table of every cell, with an `[ALL]` column.
- `13fc5cd`: a cell's next load waits while its context menu is open.
- `aa29383`: the New Videos volume is shown as a percent and stored as 0 to 1.
- `626fdd2`: settings labels, tooltips, and grouping were rewritten to be clearer.
- `e3918ac`: logs default to DEBUG for the app, WARNING for VLC, and three
  20 MB log files.
- `9479d49`: VLC's repeated thumbnail line is logged once a minute, with a
  count of the lines left out.
- `432f701`: a load error names the file. A link is logged without its query.

`7c68fc6` records the portable build that was already running, from source
`c0e2f0c`, as shipped on 2026-11-25.

## 2026-11-18 — end of a file, and attached subtitles

[Pull request #3](https://github.com/XDevMatt/alabaster-gridplayer/pull/3)
is the end-of-track blip: with When Finished set to Next or Shuffle, the start
of the file that had just ended played again before the next file. The bisect
(`83db4a9`) landed on `b14e633`, which opened non-live inputs with
`:input-repeat`. From `4f222ff`, a file that is leaving is held on its last
frame instead. Loop This File and segment loops still repeat. The notes are in
[End-of-track blip](progress/end-of-track-blip.md). GitHub marked the pull
request merged on 2026-12-06; the step commits are dated 2026-11-18, through
`634edf6` (a real-app check with three movies, on the machine named in that
commit message).

[Pull request #2](https://github.com/XDevMatt/alabaster-gridplayer/pull/2)
merged 2026-11-18 (`d7d1056`):

- `7f05b9a`: an attached subtitle is drawn, and changing subtitle encoding in
  Settings no longer reloads cells that have no subtitle file.
- `cc924c5`: a SubtitleCat file that is UTF-8 apart from a few bytes is saved
  as clean UTF-8, so one stray byte does not blank the rest. libVLC 3 reads a
  text subtitle as UTF-8 only until the first cue that is not valid UTF-8.

## 2026-11-11 — public repository cleanup

[Pull request #1](https://github.com/XDevMatt/alabaster-gridplayer/pull/1)
merged 2026-11-11 (`efa06d7`). It does not change playback. It removes the
upstream funding file and the Crowdin workflow this fork cannot run, puts the
logo at `docs/images/alabaster-gridplayer.png`, sets the fork label to
`0.2beta_rc1` (`8b8573a`; `NOTICE` now says `0.2beta_rc2`), renames the
distribution and the unpublished Chocolatey id to `alabaster-gridplayer`, and
drops internal notes from the public tree.

## 2026-11-08 — Windows portable build

- `57f21b1`: a standalone portable zip, without Inno Setup. VLC is copied in.
  ffmpeg, yt-dlp, and Deno are not.
- `33ed410`: the installer recipe uses its own install folder, Start menu, and
  file-type registrations, so a build made from it does not replace an
  installed upstream GridPlayer. No installer has been published from it.
- `60fb281`: that recipe leaves an existing playlist-extension choice as it was.

## 2026-11-04 — playlist and folder choices

Alabaster decisions on top of upstream's `.gpls` playlist, by XDevMatt:

- `4350f83`: Skip files open in other cells
  (`playlist/shuffle_avoid_open`) is on by default.
- `84eae4f`: a dropped or added folder follows Files to play, so Videos only
  leaves audio out.
- `bd27b13`: Keep (`E`) in single-cell mode copies the playing file to a
  `_keep` folder next to its folder, then plays the next file. `K` is audio
  delay again.
- `e4ec4ba`: mouse side buttons still work when click events are disabled.
- `08892a3`: Next in a grid repaints the cell that moves on, rather than the
  whole window.

## 2026-10-30 — pictures, aspect filter, snapshots

- `96744e5`: pictures play as slides, with Files to play and a slide duration.
- `1f02307` (2026-10-31): Files to play defaults to Videos only. A picture
  dropped on its own is still taken.
- `915bcb9` (2026-10-31): Include subfolders
  (`video_defaults/dir_recursive`) is on by default.
- `623e2e5`: the aspect filter has a default in Settings and in the playlist,
  and an `[ALL]` choice.
- `0320e13`: a snapshot loads onto the cells that are still there, instead of
  crashing, and says how many it applied to.
- `5e1516c` / `f5fc651` / `236b8bc` (2026-10-23): mute is volume 0% on every
  path, and the volume step defaults to 3%.

## Playlist `.gpls` settings from upstream

These commits are by vzhd1701. They are in this tree with the GridPlayer base
this fork carries. Alabaster did not re-author them.

- `3c7f4c9` (2026-09-14): playlists are saved as JSON. The extension is `.gpls`.
- `fb80dfa` (2026-09-05): a playlist can keep its own settings, with the global
  settings as the default.
- `32a2466` (2026-10-18): Save all settings in the playlist.
- `d7fb67f` (2026-10-18): Settings marks which values the open playlist keeps
  as its own.
- `0629cc8` (2026-10-16): a value that the editor rounds or clamps keeps the
  stored value until someone edits it. Reset and inheritance go through that
  path.
- `1b4b00f` (2026-10-18): the Playlist window's settings, new videos, bookmarks,
  and lists.

`9b5e753` (2026-10-31, XDevMatt) makes a cell read the playlist's sync and
overlay values when it starts.
