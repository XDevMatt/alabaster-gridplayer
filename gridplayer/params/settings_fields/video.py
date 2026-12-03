from gridplayer.params.settings_fields import choices
from gridplayer.params.settings_fields.kinds import (
    PathListField,
    CheckboxField,
    ColorField,
    ComboField,
    CropField,
    FloatSpinField,
    SettingField,
    SpinField,
    TextField,
    When,
)
from gridplayer.params.static import (
    MAX_LIST_FAIL_WAIT_SEC,
    MAX_RATE,
    MAX_SCALE,
    MAX_SLIDE_DURATION_SEC,
    MIN_RATE,
    MIN_SCALE,
    AudioTrackMode,
    ListFailAction,
    NetworkRetryMode,
    SubtitleTrackMode,
    VideoDeinterlace,
)
from gridplayer.utils.qt import translate

VIDEO_FIELDS: tuple[SettingField, ...] = (
    ColorField(
        settings_key="video_defaults/color",
        label=translate("SettingsDialog", "Overlay color"),
    ),
    ComboField(
        settings_key="video_defaults/audio_track_mode",
        label=translate("SettingsDialog", "Audio track"),
        choices=choices.audio_track_modes,
        tooltip=translate(
            "SettingsDialog",
            "Which audio track to start with: the file's default, one in your"
            " preferred languages, or none (no audio decoded, which isn't the same as"
            " muted).",
        ),
    ),
    TextField(
        settings_key="video_defaults/audio_languages",
        label=translate("SettingsDialog", "Languages"),
        placeholder=translate("SettingsDialog", "en, ja, fr"),
        enabled_when=When(
            "video_defaults/audio_track_mode", (AudioTrackMode.PREFERRED,)
        ),
        tooltip=translate(
            "SettingsDialog",
            "Language codes or names, best first."
            " Videos that offer none of them keep their own default track.",
        ),
    ),
    CheckboxField(
        settings_key="video_defaults/external_audio_autodiscover",
        label=translate("SettingsDialog", "Detect external audio files"),
        tooltip=translate(
            "SettingsDialog",
            "Offer audio files next to the video with the same name. They're opened"
            " only when you pick one.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/audio_mode",
        label=translate("SettingsDialog", "Audio mode"),
        choices=choices.audio_modes,
    ),
    FloatSpinField(
        settings_key="video_defaults/volume",
        label=translate("SettingsDialog", "Volume"),
        minimum=0,
        maximum=1,
        decimals=2,
        step=0.05,
        tooltip=translate(
            "SettingsDialog",
            "1.00 is full volume (100%). While Muted is on, new videos start at 0%"
            " and this has no effect.",
        ),
    ),
    CheckboxField(
        settings_key="video_defaults/muted",
        label=translate("SettingsDialog", "Muted"),
        tooltip=translate(
            "SettingsDialog",
            "New videos start muted, which is volume 0%. Unmuting starts at one"
            " volume step.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/subtitle_track_mode",
        label=translate("SettingsDialog", "Subtitles"),
        choices=choices.subtitle_track_modes,
        tooltip=translate(
            "SettingsDialog",
            "Which subtitles to start with: none, ones in your preferred languages,"
            " or the file's default.",
        ),
    ),
    TextField(
        settings_key="video_defaults/subtitle_languages",
        label=translate("SettingsDialog", "Languages"),
        placeholder=translate("SettingsDialog", "en, ja, fr"),
        enabled_when=When(
            "video_defaults/subtitle_track_mode", (SubtitleTrackMode.PREFERRED,)
        ),
        tooltip=translate(
            "SettingsDialog",
            "Language codes or names, best first."
            " Videos that offer none of them are shown without subtitles.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/subtitle_encoding",
        label=translate("SettingsDialog", "Text encoding"),
        choices=choices.subtitle_encodings,
        tooltip=translate(
            "SettingsDialog",
            "Encoding for subtitle files that aren't UTF-8. UTF-8 is detected"
            " automatically. Doesn't affect ASS and SSA subtitles.",
        ),
    ),
    CheckboxField(
        settings_key="video_defaults/external_subtitle_autodiscover",
        label=translate("SettingsDialog", "Detect external subtitle files"),
        tooltip=translate(
            "SettingsDialog",
            "Offer subtitle files with the same name as the video, from the"
            " video's folder and the subtitle search folders. They're opened"
            " when you pick one. A clear sidecar is also attached as the video"
            " loads.",
        ),
    ),
    PathListField(
        settings_key="subtitles/search_folders",
        label=translate("SettingsDialog", "Subtitle search folders"),
        browse_title=translate("SettingsDialog", "Add subtitle search folder"),
        tooltip=translate(
            "SettingsDialog",
            "Folders to search for subtitle files when a video loads, after the"
            " video's own folder. The first is your Downloads folder. Each"
            " folder is scanned, plus one level of subfolders. Auto-attach only"
            " happens for a clear match.",
        ),
    ),
    FloatSpinField(
        settings_key="video_defaults/scale",
        label=translate("SettingsDialog", "Zoom"),
        minimum=MIN_SCALE,
        maximum=MAX_SCALE,
        decimals=1,
        step=0.1,
    ),
    CheckboxField(
        settings_key="video_defaults/zoom_to_cursor",
        label=translate("Zoom", "Zoom to cursor"),
        tooltip=translate(
            "SettingsDialog",
            "Zoom toward the mouse pointer instead of the alignment point. Resetting"
            " the zoom also recenters the picture.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/cell_view_mode",
        label=translate("SettingsDialog", "View mode"),
        choices=choices.cell_view_modes,
        buttons=True,
        tooltip=translate(
            "SettingsDialog",
            "Fill: covers the cell, cutting off the edges.\n"
            "Fit: the whole picture, with bars.\n"
            "Stretch: covers the cell, changing the picture's shape.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/aspect_ratio",
        label=translate("SettingsDialog", "Aspect ratio"),
        choices=choices.aspect_ratios,
        tooltip=translate(
            "SettingsDialog",
            "The shape new videos are shown in. Default keeps each video's own, or the"
            " one its channel list gives. A ratio picked here wins over the list's.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/crop_ratio",
        label=translate("SettingsDialog", "Crop"),
        choices=choices.crop_ratios,
        tooltip=translate(
            "SettingsDialog",
            "Cut the picture to a shape, or by the margins below.",
        ),
    ),
    CropField(
        settings_key="video_defaults/crop",
        label=translate("SettingsDialog", "Margins"),
        enabled_when=When("video_defaults/crop_ratio", ("",)),
    ),
    ComboField(
        settings_key="video_defaults/anchor",
        label=translate("SettingsDialog", "Alignment"),
        choices=choices.anchors,
        tooltip=translate(
            "SettingsDialog",
            "Where the picture sits in its cell: which side keeps it when it is cut"
            " or has bars. Zoom goes about this point too.",
        ),
    ),
    CheckboxField(
        settings_key="video_defaults/shift_past_edges",
        label=translate("SettingsDialog", "Allow moving past the edges"),
        tooltip=translate(
            "SettingsDialog",
            "Let a moved or zoomed picture go past the cell's edges, as long as half"
            " of it stays in view.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/transform",
        label=translate("SettingsDialog", "Transform"),
        choices=choices.transforms,
    ),
    ComboField(
        settings_key="video_defaults/deinterlace",
        label=translate("SettingsDialog", "Deinterlace"),
        choices=choices.deinterlace_states,
        buttons=True,
        tooltip=translate(
            "SettingsDialog",
            "Automatic: only videos marked as interlaced.\n"
            "On: always. Use it if you see combing on moving edges.\n"
            "Off: never.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/deinterlace_mode",
        label=translate("SettingsDialog", "Mode"),
        choices=choices.deinterlace_modes,
        enabled_when=When(
            "video_defaults/deinterlace", (VideoDeinterlace.AUTO, VideoDeinterlace.ON)
        ),
        tooltip=translate(
            "SettingsDialog",
            "Auto: VLC chooses (currently X).\n"
            "Yadif (2x), Bob and Phosphor double the frame rate, which costs more"
            " with many videos.\n"
            "With hardware decoding, the GPU may use another mode it supports.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/end_action",
        label=translate("SettingsDialog", "When finished"),
        choices=choices.end_actions,
    ),
    CheckboxField(
        settings_key="video_defaults/dir_recursive",
        label=translate("Folder Navigation", "Include subfolders"),
        tooltip=translate(
            "Folder Navigation",
            "A dropped or added folder brings the files in its subfolders too,"
            " and next, previous and random files also come from subfolders.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/aspect_filter",
        label=translate("Aspect Filter", "Other orientation"),
        choices=choices.aspect_filters,
        buttons=True,
        tooltip=translate(
            "Aspect Filter",
            "What next, previous and random do with a file whose orientation"
            " (portrait or landscape) is not the cell's.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/media_kind",
        label=translate("Media Kind", "Files to play"),
        choices=choices.media_kinds,
        buttons=True,
        tooltip=translate(
            "Media Kind",
            "Which files of the folder next, previous and random go on to. All"
            " media includes audio; Videos only skips audio and pictures.",
        ),
    ),
    SpinField(
        settings_key="video_defaults/slide_duration",
        label=translate("Media Kind", "Slide duration"),
        minimum=1,
        maximum=MAX_SLIDE_DURATION_SEC,
        suffix=translate("SettingsDialog", "(sec)"),
        tooltip=translate(
            "Media Kind",
            "How long a picture shows before When finished is done.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/list_end_action",
        label=translate("Lists", "When list ends"),
        choices=choices.list_end_actions,
        tooltip=translate(
            "Lists",
            "What a cell playing a list does after the last item.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/list_fail_action",
        label=translate("When Video Fails", "When video fails"),
        choices=choices.list_fail_actions,
        buttons=True,
        tooltip=translate(
            "When Video Fails",
            "For cells playing a list. Play next doesn't reload a video"
            " that's gone or refused.",
        ),
    ),
    SpinField(
        settings_key="video_defaults/list_fail_wait",
        label=translate("When Video Fails", "Next after"),
        minimum=0,
        maximum=MAX_LIST_FAIL_WAIT_SEC,
        special_text=translate("When Video Fails", "At once"),
        suffix=translate("SettingsDialog", "(sec)"),
        enabled_when=When(
            "video_defaults/list_fail_action", (ListFailAction.PLAY_NEXT,)
        ),
    ),
    CheckboxField(
        settings_key="video_defaults/random_loop",
        label=translate("SettingsDialog", "Start at random position"),
    ),
    ComboField(
        settings_key="video_defaults/initial_state",
        label=translate("SettingsDialog", "Initial state"),
        choices=choices.initial_states,
        buttons=True,
    ),
    FloatSpinField(
        settings_key="video_defaults/rate",
        label=translate("SettingsDialog", "Playback speed"),
        minimum=MIN_RATE,
        maximum=MAX_RATE,
        decimals=2,
        step=0.1,
    ),
    ComboField(
        settings_key="video_defaults/stream_quality",
        label=translate("SettingsDialog", "Stream quality"),
        choices=choices.stream_qualities,
    ),
    SpinField(
        settings_key="video_defaults/quality_adapt_delay",
        label=translate("SettingsDialog", "Adapt after"),
        minimum=1,
        maximum=3600,
        suffix=translate("SettingsDialog", "(sec)"),
        enabled_when=When("video_defaults/stream_quality", ("auto",)),
        tooltip=translate(
            "SettingsDialog",
            "How long a video must keep its new size before Auto quality adjusts.",
        ),
    ),
    ComboField(
        settings_key="video_defaults/network_retry_mode",
        label=translate("SettingsDialog", "On network error"),
        choices=choices.network_retry_modes,
    ),
    SpinField(
        settings_key="video_defaults/network_retry_times",
        label=translate("SettingsDialog", "Attempts"),
        minimum=1,
        maximum=1000,
        enabled_when=When(
            "video_defaults/network_retry_mode", (NetworkRetryMode.TIMES,)
        ),
    ),
    SpinField(
        settings_key="video_defaults/auto_reload_timer",
        label=translate("SettingsDialog", "Auto reload time"),
        minimum=0,
        maximum=1000,
        special_text=translate("SettingsDialog", "Disabled"),
        suffix=translate("SettingsDialog", "(min)"),
        tooltip=translate(
            "SettingsDialog",
            "Live streams only: reload the stream every this many minutes. 0 = never.",
        ),
    ),
)
