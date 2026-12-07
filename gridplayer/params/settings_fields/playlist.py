from gridplayer.params import env
from gridplayer.params.settings_fields import choices
from gridplayer.params.settings_fields.kinds import (
    CheckboxField,
    ComboField,
    FloatSpinField,
    SettingField,
    SpinField,
    When,
)
from gridplayer.params.static import (
    MAX_SEEK_STEP_SECONDS,
    MIN_SEEK_STEP_SECONDS,
    QUIT_SAVE_TIMEOUT_MS,
    GridMode,
)
from gridplayer.utils.qt import translate

# the grid options that only mean something in one kind of grid
_GRID_AUTO = (GridMode.AUTO_ROWS, GridMode.AUTO_COLS)
_GRID_FIXED = (GridMode.FIXED,)


def _drop_action_tooltip() -> str:
    tooltip = translate(
        "SettingsDialog",
        'Hold the "Hold to switch drop action" key (see Shortcuts) while'
        " dropping to do the other action.",
    )

    if not env.IS_LINUX:
        return tooltip

    gnome_note = translate(
        "SettingsDialog",
        "On GNOME, dropping files from the file manager only honors Shift."
        " Ctrl and Alt still work when dragging videos inside the player.",
    )

    return f"{tooltip}\n\n{gnome_note}"


def _quit_prompt_tooltip() -> str:
    text = translate(
        "SettingsDialog",
        "Off: quitting discards unsaved changes and closes at once. On: you are"
        " asked, and quitting still does not wait. If you don't answer within"
        " {SECONDS} seconds, the playlist is saved as a new copy next to the"
        " original and the player closes. The original file is not replaced."
        " Closing a playlist, or opening another, still follows Unsaved changes"
        " on close.",
    )
    return text.format(SECONDS=QUIT_SAVE_TIMEOUT_MS // 1000)


PLAYLIST_FIELDS: tuple[SettingField, ...] = (
    CheckboxField(
        settings_key="playlist/save_all_settings",
        label=translate("SettingsDialog", "Save all settings in the playlist"),
        tooltip=translate(
            "SettingsDialog",
            "Saves every Playlist and New Videos setting in the playlist, so it plays"
            " the same anywhere. Later changes to these defaults no longer reach it.",
        ),
    ),
    ComboField(
        settings_key="playlist/settings_source",
        label=translate("SettingsDialog", "Where settings come from"),
        choices=choices.settings_sources,
        tooltip=translate(
            "SettingsDialog",
            "Player: a playlist uses these settings. Settings stored in its file"
            " are left unused, and removed the next time that playlist is saved."
            " Opening a playlist does not change the file. Playlist file: settings"
            " stored in the file are used.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/prompt_save_on_quit",
        label=translate("SettingsDialog", "Ask before quitting with unsaved changes"),
        tooltip=_quit_prompt_tooltip,
    ),
    ComboField(
        settings_key="playlist/unsaved_changes",
        label=translate("SettingsDialog", "Unsaved changes on close"),
        choices=choices.unsaved_changes_modes,
        tooltip=translate(
            "SettingsDialog",
            "Auto save only works for a playlist that's already saved to a file."
            " Otherwise it discards or asks.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/save_window",
        label=translate("SettingsDialog", "Save window position and size"),
    ),
    CheckboxField(
        settings_key="playlist/save_position",
        label=translate("SettingsDialog", "Save where each video is up to"),
        tooltip=translate(
            "SettingsDialog",
            "Reopening the playlist goes on from the same time in each cell.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/save_state",
        label=translate(
            "SettingsDialog", "Save whether each video is playing or paused"
        ),
    ),
    CheckboxField(
        settings_key="playlist/save_paths_relative",
        label=translate("SettingsDialog", "Save video paths relative to playlist file"),
        tooltip=translate(
            "SettingsDialog",
            "So you can move the playlist together with its videos. Links and paths"
            " on another drive stay as they are.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/pause_background_videos",
        label=translate("Playlist Settings", "Pause the other videos in single mode"),
        tooltip=translate(
            "Playlist Settings",
            "While one video fills the window, the ones behind it pause, and"
            " go on when you go back to the grid.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/pause_minimized",
        label=translate("Playlist Settings", "Pause videos when minimized"),
    ),
    CheckboxField(
        settings_key="playlist/bookmarks_shared",
        label=translate(
            "Playlist Settings", "Share bookmarks between cells with the same file"
        ),
        tooltip=translate(
            "SettingsDialog",
            "On: cells playing the same file share its bookmarks, and they stay when a"
            " cell closes.\nOff: each cell has its own, removed when the cell closes.",
        ),
    ),
    FloatSpinField(
        settings_key="playlist/seek_step_short",
        label=translate("SettingsDialog", "Short seek"),
        minimum=MIN_SEEK_STEP_SECONDS,
        maximum=MAX_SEEK_STEP_SECONDS,
        decimals=3,
        step=1.0,
        suffix=translate("SettingsDialog", "(sec)"),
    ),
    FloatSpinField(
        settings_key="playlist/seek_step_medium",
        label=translate("SettingsDialog", "Medium seek"),
        minimum=MIN_SEEK_STEP_SECONDS,
        maximum=MAX_SEEK_STEP_SECONDS,
        decimals=3,
        step=1.0,
        suffix=translate("SettingsDialog", "(sec)"),
    ),
    FloatSpinField(
        settings_key="playlist/seek_step_long",
        label=translate("SettingsDialog", "Long seek"),
        minimum=MIN_SEEK_STEP_SECONDS,
        maximum=MAX_SEEK_STEP_SECONDS,
        decimals=3,
        step=1.0,
        suffix=translate("SettingsDialog", "(sec)"),
    ),
    SpinField(
        settings_key="playlist/zoom_step",
        label=translate("SettingsDialog", "Zoom"),
        minimum=1,
        maximum=100,
        suffix="%",
        tooltip=translate(
            "SettingsDialog",
            "How much each zoom in or out step changes the zoom, as a share of the"
            " whole picture (100% = 1x), or of what's on screen with Proportional"
            " zoom.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/zoom_proportional",
        label=translate("SettingsDialog", "Proportional zoom"),
        tooltip=translate(
            "SettingsDialog",
            "Each step zooms by the same share of what's on screen, so it feels the same"
            " at 2x and 8x.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/folder_skip_hidden",
        label=translate("SettingsDialog", "Skip hidden and system files"),
        tooltip=translate(
            "SettingsDialog",
            "Skip hidden files and folders, and system folders like the recycle bin.",
        ),
    ),
    SpinField(
        settings_key="playlist/folder_max_entries",
        label=translate("SettingsDialog", "Scan limit"),
        minimum=0,
        maximum=1000000,
        special_text=translate("SettingsDialog", "No limit"),
        tooltip=translate(
            "SettingsDialog",
            "How many files and folders to look through when a folder is added or"
            " next, previous and random go through subfolders, counting everything"
            " (folders, text files), not just media.\nStops a drop of a whole drive"
            " from hanging the app. 0 = no limit.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/shuffle_avoid_open",
        label=translate("SettingsDialog", "Skip files open in other cells"),
        tooltip=translate(
            "SettingsDialog",
            "Random play skips files already open in other cells when it can.",
        ),
    ),
    ComboField(
        settings_key="playlist/seek_sync_mode",
        label=translate("SettingsDialog", "Seek sync mode"),
        choices=choices.seek_sync_modes,
        buttons=True,
        tooltip=translate(
            "SettingsDialog",
            "Seeking one video seeks the others too.\n"
            "Percent: to the same share of their length.\n"
            "Timecode: to the same time.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/view_sync",
        label=translate("Sync", "Sync zoom and position"),
        tooltip=translate(
            "Sync",
            "Zooming or panning one video does the same in the others.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/pause_sync",
        label=translate("Sync", "Sync play and pause"),
    ),
    CheckboxField(
        settings_key="playlist/rate_sync",
        label=translate("Sync", "Sync speed"),
    ),
    CheckboxField(
        settings_key="playlist/disable_mouse_click_events",
        label=translate("Playlist Settings", "Disable mouse click events"),
        tooltip=translate(
            "SettingsDialog",
            "Clicks on a video do nothing, such as pause or single mode. Keys still"
            " work.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/disable_mouse_wheel_events",
        label=translate("Playlist Settings", "Disable mouse wheel events"),
        tooltip=translate(
            "SettingsDialog",
            "The mouse wheel over a video does nothing, such as volume or seek."
            " Keys still work.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/disable_overlay",
        label=translate("Playlist Settings", "Disable overlay"),
        tooltip=translate(
            "Playlist Settings",
            "Never show the info and controls drawn over each video.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/show_overlay_border",
        label=translate("Playlist Settings", "Show overlay border for active video"),
    ),
    CheckboxField(
        settings_key="playlist/show_full_path_title",
        label=translate("SettingsDialog", "Show full path in cell title"),
        tooltip=translate(
            "SettingsDialog",
            "Local files show their whole path on the cell. A narrow cell cuts"
            " it in the middle. On software-overlay cells the whole path is in"
            " a tooltip; over hardware video cells there is no tooltip, so use"
            " single mode to see a long path in full. Links keep the name the"
            " page gives them.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/overlay_hide_on_timeout",
        label=translate("Playlist Settings", "Hide overlay after timeout"),
    ),
    SpinField(
        settings_key="playlist/overlay_timeout",
        label=translate("SettingsDialog", "Overlay timeout"),
        minimum=1,
        maximum=60,
        suffix=translate("SettingsDialog", "(sec)"),
        enabled_when=When("playlist/overlay_hide_on_timeout"),
    ),
    CheckboxField(
        settings_key="playlist/shuffle_on_load",
        label=translate("Playlist Settings", "Shuffle on load"),
    ),
    ComboField(
        settings_key="playlist/grid_mode",
        label=translate("SettingsDialog", "Grid mode"),
        choices=choices.grid_modes,
    ),
    SpinField(
        settings_key="playlist/grid_size",
        label=translate("SettingsDialog", "Grid size"),
        minimum=0,
        maximum=1000,
        special_text=translate("SettingsDialog", "Auto"),
        shown_when=When("playlist/grid_mode", _GRID_AUTO),
        tooltip=translate(
            "SettingsDialog",
            "Cells per row (Rows First) or per column (Columns First). Auto (0)"
            " keeps the grid as square as it can.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/grid_fit",
        label=translate("SettingsDialog", "Fit grid cells"),
        shown_when=When("playlist/grid_mode", _GRID_AUTO),
        tooltip=translate(
            "SettingsDialog",
            "When the last row or column isn't full, its cells stretch to fill it.",
        ),
    ),
    SpinField(
        settings_key="playlist/grid_rows",
        label=translate("SettingsDialog", "Rows"),
        minimum=1,
        maximum=100,
        shown_when=When("playlist/grid_mode", _GRID_FIXED),
    ),
    SpinField(
        settings_key="playlist/grid_cols",
        label=translate("SettingsDialog", "Columns"),
        minimum=1,
        maximum=100,
        shown_when=When("playlist/grid_mode", _GRID_FIXED),
    ),
    CheckboxField(
        settings_key="playlist/grid_preallocate",
        label=translate("SettingsDialog", "Show all cells even when empty"),
        shown_when=When("playlist/grid_mode", _GRID_FIXED),
        tooltip=translate(
            "SettingsDialog",
            "Always show every row and column, with empty cells. When off, the grid"
            " shrinks to the cells in use.",
        ),
    ),
    ComboField(
        settings_key="playlist/drop_action_internal",
        label=translate("SettingsDialog", "In-window drag"),
        choices=choices.drop_internal,
        buttons=True,
        tooltip=_drop_action_tooltip(),
    ),
    ComboField(
        settings_key="playlist/drop_action_external",
        label=translate("SettingsDialog", "File drop"),
        choices=choices.drop_external,
        buttons=True,
        tooltip=_drop_action_tooltip(),
    ),
    ComboField(
        settings_key="playlist/add_mode",
        label=translate("Adding", "Cells for added files"),
        choices=choices.add_modes,
        tooltip=translate(
            "Adding",
            "How many cells to use for added files, folders and playlists.\n"
            "One per item: each file and folder gets its own cell.\n"
            "One for all: everything in one cell.\n"
            "One per video: every video gets its own cell, even inside folders and"
            " playlists.\n"
            "Ask: choose each time.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/warn_many_cells",
        label=translate("SettingsDialog", "Warn about too many cells"),
        tooltip=translate(
            "SettingsDialog",
            "Ask before adding more cells at once than the number below. Too many can"
            " freeze the player.",
        ),
    ),
    # Alabaster: how many is many, in place of the fixed MANY_CELLS
    SpinField(
        settings_key="playlist/many_cells_count",
        label=translate("SettingsDialog", "Warn above"),
        minimum=2,
        maximum=100,
        suffix=translate("SettingsDialog", "cells"),
        enabled_when=When("playlist/warn_many_cells"),
        tooltip=translate(
            "SettingsDialog",
            "How many cells can be added at once without a warning.",
        ),
    ),
    ComboField(
        settings_key="playlist/list_view",
        label=translate("SettingsDialog", "List view"),
        choices=choices.list_views,
        tooltip=translate(
            "SettingsDialog",
            "How items are shown in the List window: titles, titles with paths or links,"
            " or just paths or links.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/list_thumbnails",
        label=translate("SettingsDialog", "Thumbnails when available"),
        tooltip=translate(
            "SettingsDialog",
            "Show thumbnails, channel, views and upload date for lists from sites like"
            " YouTube.",
        ),
    ),
    CheckboxField(
        settings_key="playlist/list_get_info",
        label=translate("SettingsDialog", "Get info automatically"),
        tooltip=translate(
            "SettingsDialog",
            "Look up titles, lengths and thumbnails for files and links you add to a"
            " list. When off, use Get Info in the List window.",
        ),
    ),
    ComboField(
        settings_key="playlist/list_update",
        label=translate("SettingsDialog", "Update linked lists"),
        choices=choices.list_update_txts,
        tooltip=translate(
            "SettingsDialog",
            "How often linked lists update from their source. You can change it for each"
            " list in its List window.",
        ),
    ),
)
