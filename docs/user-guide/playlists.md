# Playlists and snapshots

Alabaster uses the word *playlist* for two things:

- A **saved playlist** (`.gpls` file) stores your whole grid so you can open it
  again later.
- A **playlist cell** is one cell that plays a list of files, for example a
  folder you dropped on the grid.

## Save your grid as a playlist

A saved playlist is a `.gpls` file. It holds:

- the cells (videos and their per-cell settings)
- the grid layout
- the window position, when **Save window position and size** is on
- snapshots
- bookmarks
- media lists
- Alabaster per-cell profiles

Alabaster writes `.gpls` files as JSON. You can still open older GridPlayer
playlists saved in the legacy text format.

If some of the media files a playlist names are gone, Alabaster shows one
summary of those paths, with a count and Copy, and plays the files that
were found. Paths stay as the playlist saved them.

For where these files live, see [Data folder and portable mode](../reference/data-folder.md).
For single-cell lists (`L`), see [Lists](lists.md); for what each cell
saves, see [Per-cell settings](profiles.md).

All of these are on the right-click menu:

| To do this | Menu item | Key |
| --- | --- | --- |
| Save the grid | **Save Playlist** | `Ctrl+S` |
| Save it under another name | **Save Playlist As** | `Ctrl+Shift+S` |
| Open a saved playlist | **Open Playlist** | `Ctrl+O` |
| Open one you used lately | **Recent Playlists** | |
| Close the playlist | **Close Playlist** | `Ctrl+Shift+Q` |

**Recent Playlists** is there while **Enable recent list** is on (Settings,
General, Player, History; on by default). It keeps the last 10, which you can
change with **Maximum size**. **Reopen last playlist on startup** (off by
default) opens the last one when the app starts.

What happens to unsaved changes when you close the playlist or open another
one is **Unsaved changes on close** (Settings, Defaults, Playlist, Saving /
Restoring). The default is **Discard Changes**, so save before you close.

**Where settings come from** is on that same page. **Playlist file** (the
default) uses the settings stored in the `.gpls` file. **Player** uses this
player's settings instead. Opening a playlist never writes to the file. With
**Player**, settings stored in the file are left unused, and they are removed
the next time you save that playlist. The cells, their layout, bookmarks and
lists stay.

Quitting never waits, and with the defaults it does not save. **Ask before
quitting with unsaved changes** is off. **Unsaved changes on close** is
**Discard Changes**. Quitting then throws unsaved changes away and closes at
once. Nothing is written, and the app does not pause to ask. An Auto Save
choice still saves a playlist that already has a file, without asking.

Turn the question on and it is shown. If it is not answered within 5
seconds, Alabaster saves a new copy next to the original, named
`name (unsaved MM-DD HHMM).gpls`, and closes. That copy happens only for
this question. The original file is not replaced. If that name is already
there, the copy's name gains a number, so nothing already on disk is
overwritten. A playlist that has never been saved is closed without writing
a file when the question times out.

While the playlist has unsaved changes, the window title ends with `*`.
Saving or opening a playlist takes it off. Changing a cell's volume,
including mute, does not mark the playlist unsaved, does not add the `*`,
and does not bring up a save question on its own. The volume is still stored
when you save the playlist for another reason.

## Play a folder

Drag a folder onto the grid. You get one cell that plays the media files in
that folder as a playlist, in name order, and the files in its subfolders
too when **Include subfolders** is on. Which files go on the list follows
**Files to play** (below): with the default, **Videos only**, audio files and
pictures are left off.

### Choose which files play

The **Files to play** setting decides which files of a folder go on the
list of a folder you drop or add (and when that list is read again), and
which files **Next**, **Previous** and **Play Random File** go on to when a
cell plays a single file from that folder. A list saved by an earlier build keeps
the files it has until it is read again. Files you drop one by one are
always taken.

It is in Settings, Defaults, New Videos, Playback, and for one cell on the
right-click menu under **Playback > Files to Play**. The choices are:

- **All media**: every media file: videos, audio and pictures.
- **Videos only** (the default): video files only. Audio files and pictures
  are skipped.
- **Images only**: pictures only.

### Include subfolders

**Include subfolders** (`video_defaults/dir_recursive`, on by default)
decides whether a folder you drop or add is read with its subfolders. For
a cell that plays a single file, when it's on, **Next**, **Previous** and
**Play Random File** also go through the subfolders of that file's folder.
It is in Settings, Defaults, New Videos, Playback, and on the right-click menu
under **Playback**.

### Scan limit for large folders

When Alabaster reads a folder and its subfolders, it stops after it has looked
at a set number of items. This keeps the app from hanging if you drop a whole
drive by mistake.

The setting is **Scan limit**, in Settings, Defaults, Playlist, Folder
Navigation.

| Setting key | Default | Range |
| --- | --- | --- |
| `playlist/folder_max_entries` | `50000` | `0` to `1000000`. `0` means no limit. |

Keep in mind:

- The limit counts every file **and** folder looked at, not only media files.
- Only media files are added, of the kinds **Files to play** says.
- The limit applies to every folder read with its subfolders: a dropped
  folder, **Add Folder**, and **Next**, **Previous** and **Play Random File**
  while **Include subfolders** is on.

## Use a randomized playlist

There are two different commands.

**Play Random File** (`Shift+N`) plays another file at random. It goes through
every entry once, in random order, before any entry repeats. This is not
true shuffle, where the same file can come up twice in a row. With **When
finished** set to **Play random file**, the cell does this by itself at the
end of each file.

How it works:

- **Each cell has its own order.** Playing at random in one cell doesn't
  affect others.
- **Every entry plays once per round.** When the round ends, a new random
  order starts. In a playlist cell, that happens only when **When list ends** is
  **Start over** (the default); otherwise the list ends as that setting says.
- **New files join the current round.** Files added mid-round are placed at
  random among the entries not yet played.
- **You can step back.** Press `Shift+B` to go back through what already
  played.
- **The order isn't saved.** It lasts only while the app is open.

**Randomize List** (`Ctrl+Shift+N`, on the right-click menu under **Playback**
in a playlist cell) puts the cell's list itself in a random order once, with the
item playing at the top. **Next** then plays straight down the new order, which
stays with the list.

## Save and restore grid states (snapshots)

A snapshot stores the state of the grid in one of ten slots, `0` to `9`.
Snapshots are saved with the playlist.

| To do this | Press |
| --- | --- |
| Save a snapshot to slot 0-9 | `Ctrl+Alt+0` ... `Ctrl+Alt+9` |
| Load a snapshot from slot 0-9 | `Ctrl+0` ... `Ctrl+9` |

If the grid no longer matches the snapshot (for example, you closed some
cells), Alabaster applies the snapshot to the cells that are still there and
shows a warning: **Snapshot applied to N of M cells**.
