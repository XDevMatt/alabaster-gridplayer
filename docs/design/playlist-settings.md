# Playlist settings decisions

Decisions for how a `.gpls` playlist uses settings, how quitting saves, and
what counts as a change. The two-way file-authority enforcer and the floating
settings overview are later work and are not part of this.

## Where settings come from

**Where settings come from** (`playlist/settings_source`) is **Playlist file**
by default, which is the behavior opening a playlist already had: settings
stored in the file are applied.

**Player** means the player's settings are used.

- Opening a `.gpls` file ignores the settings embedded in it.
- Opening never writes the file.
- Those embedded settings are removed only on that playlist's next save.
  The cells, their order, bookmarks and lists stay in the file.

## Quitting

Quitting never blocks on a question.

**Ask before quitting with unsaved changes** (`playlist/prompt_save_on_quit`)
is off by default. Closing a playlist or opening another one still follows
**Unsaved changes on close**.

When the question is on and the playlist has unsaved changes, it is shown. If
it is not answered within 5 seconds, the playlist is saved as a new copy
named `name (unsaved MM-DD HHMM).gpls` next to the original, and the app
closes. The original is never overwritten. If that name is already taken, the
copy's name gains a number. A playlist that has never been saved is closed
without writing a file when the question times out.

## Volume

A change of a cell's volume does not mark the playlist unsaved, and mute does
not either: mute is volume 0. Neither one by itself asks to save. The volume
is still written when the playlist is saved for another reason.
