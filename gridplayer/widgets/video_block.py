import logging
import random
import secrets
from functools import partial
from operator import attrgetter
from pathlib import Path

from pydantic_extra_types.color import Color
from PyQt5 import sip
from PyQt5.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QCursor
from PyQt5.QtWidgets import QStackedLayout, QWidget

from gridplayer.dialogs.input_dialog import (
    QCustomSpinboxTimeInput,
)
from gridplayer.dialogs.rename_dialog import QVideoRenameDialog
from gridplayer.exceptions import PlayerException
from gridplayer.models.audio_selection import (
    AudioDisabled,
)
from gridplayer.models.bookmark import Bookmark
from gridplayer.models.media_list import (
    ListItem,
    MediaList,
)
from gridplayer.models.seek_mark import SeekMark, SeekMarkKind
from gridplayer.models.stream import (
    Streams,
)
from gridplayer.models.video import (
    Video,
    VideoBlockMime,
)
from gridplayer.params import env
from gridplayer.params.extensions import is_image_name
from gridplayer.params.static import (
    CHROME_MIN_SIZE,
    MAX_RATE,
    MIN_RATE,
    OVERLAY_ACTIVITY_EVENT,
    OWN_ASPECT_RATIO,
    PLAYER_ID_LENGTH,
    VideoCrop,
    VideoDeinterlace,
    VideoDeinterlaceMode,
    VideoEndAction,
    VideoInitialState,
    VideoTransform,
)
from gridplayer.playlist_settings import PlaylistSettings
from gridplayer.settings import Settings
from gridplayer.utils.drop_zone import DropIndicator
from gridplayer.utils.keymap import MouseButtonSequence, is_side_button
from gridplayer.utils.libvlc_options_parser import (
    get_vlc_options,
    is_deinterlace_reload_needed,
    is_reopen_needed,
)
from gridplayer.utils.menu_deferral import hold_while_menu_open
from gridplayer.utils.qt import MILLISECONDS, qt_connect, translate
from gridplayer.utils.sponsorblock import (
    segment_mark,
)
from gridplayer.utils.step_sizes import seek_step_ms
from gridplayer.utils.url_resolve.static import ResolvedVideo
from gridplayer.utils.url_resolve.url_resolve import VideoURLResolver
from gridplayer.utils.volume import mute_as_zero
from gridplayer.vlc_player.async_release import delete_later
from gridplayer.vlc_player.static import (
    DISABLED_TRACK,
    SEEK_ARRIVAL_MS,
    MediaInput,
    SeekLanding,
    arriving_time,
    is_end_a_loop,
    is_loop_wrapped,
    seek_landing,
)
from gridplayer.widgets.cell_chrome import (
    chrome_color_on_cell,
    paint_idle_disc,
    paint_solid_outline,
)
from gridplayer.widgets.stacked_layout_floating import QStackedLayoutFloating
from gridplayer.widgets.video_block_audio import AudioControl
from gridplayer.widgets.video_block_auto_rotate import AutoRotateControl
from gridplayer.widgets.video_block_bookmarker import Bookmarker
from gridplayer.widgets.video_block_chapters import ChapterControl
from gridplayer.widgets.video_block_guards import (
    only_initialized,
    only_seekable,
    only_with_video_tacks,
)
from gridplayer.widgets.video_block_loop import LoopControl
from gridplayer.widgets.video_block_navigation import NavigationControl
from gridplayer.widgets.video_block_recovery import RecoveryControl
from gridplayer.widgets.video_block_screenshot import ScreenshotControl
from gridplayer.widgets.video_block_sponsorblock import SponsorBlockControl
from gridplayer.widgets.video_block_status import StatusControl
from gridplayer.widgets.video_block_stream import StreamControl
from gridplayer.widgets.video_block_subtitlecat import SubtitleCatControl
from gridplayer.widgets.video_block_subtitles import SubtitleControl
from gridplayer.widgets.video_block_view import ViewControl
from gridplayer.widgets.video_frame_vlc_base import VideoFrameVLC
from gridplayer.widgets.video_overlay import (
    OverlayBlock,
    OverlayBlockChild,
    OverlayBlockFloating,
    OverlayFakeInvisible,
    is_layered_child_supported,
)
from gridplayer.widgets.video_status import (
    LoadStage,
    VideoStatus,
)

IN_PROGRESS_THRESHOLD_MS = 500

# Faster and Slower (C and X): 5% a press, kept between MIN_RATE and MAX_RATE
RATE_STEP = 0.05

# A seek sends the time backwards the same way the end of a pass does, and the
# player takes a few time updates to settle on the new position. Loop detection
# stays off for this long after one, so an update sent before the seek landed
# is not mistaken for the video wrapping around.
SEEK_SETTLE_MS = 500

# VLC's adaptive demuxer turns a seek down while it is still restarting its
# streams for the one before -- "not seekable" in its own log, and nothing
# else to say so -- and plays on from where that one took it. Made again once
# the time shows up where the seek could never have landed, it takes.
SEEK_RETRIES = 2

# the end actions that take the video out of its cell: closed, or another
# file put in its place
LEAVING_END_ACTIONS = frozenset(
    {
        VideoEndAction.NEXT_FILE,
        VideoEndAction.PREVIOUS_FILE,
        VideoEndAction.SHUFFLE_FILE,
        VideoEndAction.CLOSE,
    }
)


class VideoBlock(QWidget):
    load_video = pyqtSignal(MediaInput)

    about_to_close = pyqtSignal(str)

    sync_percent_single = pyqtSignal(float)
    sync_time_single = pyqtSignal(MILLISECONDS)
    sync_percent = pyqtSignal(float)
    sync_time = pyqtSignal(MILLISECONDS)
    # the others paused for a step to the next or the previous frame
    sync_paused = pyqtSignal(bool)
    # what the viewer had this one do, for the others to follow where that
    # is synced: played or paused, zoomed or moved (a SyncedView), the speed
    sync_pause = pyqtSignal(bool)
    sync_view = pyqtSignal(object)
    sync_rate = pyqtSignal(float)
    # the view, for the others to follow this once
    sync_view_single = pyqtSignal(object)

    time_change = pyqtSignal(MILLISECONDS, MILLISECONDS)
    volume_change = pyqtSignal(float)
    label_change = pyqtSignal(str)
    # the cell is closing, for a window open on it to close with it
    closing = pyqtSignal()
    # which item of its list it plays, "3/12", empty for a cell with no list
    list_place_change = pyqtSignal(str)
    color_change = pyqtSignal(str)
    loop_start_change = pyqtSignal(float)
    loop_end_change = pyqtSignal(float)
    seek_marks_change = pyqtSignal(tuple)
    is_paused_change = pyqtSignal(bool)
    is_stopped_change = pyqtSignal(bool)
    is_muted_change = pyqtSignal(bool)
    info_change = pyqtSignal(str)
    is_in_progress_change = pyqtSignal()
    is_active_change = pyqtSignal(bool)
    is_audio_present_change = pyqtSignal(bool)

    def __init__(self, video_driver, context, **kwargs):
        super().__init__(**kwargs)

        self._log = logging.getLogger(self.__class__.__name__)

        # Internal
        self.video_driver_cls = video_driver
        self.id = secrets.token_hex(PLAYER_ID_LENGTH)
        self._ctx = context

        # Static Params
        self.video_params: Video | None = None

        # Runtime Params
        self._is_error = False
        self._is_active = False
        self._is_closing = False
        self._drop_indicator = DropIndicator.NONE

        self._title = None
        self._color = None
        self._default_title = None
        self.is_live = False
        self.streams = Streams()

        self._is_state_change_in_progress = False

        # a pause or a play asked for while the last one has not landed yet
        self._pending_pause: bool | None = None

        # paused or not, whichever the change in progress is heading for
        self._pause_moving_to = False

        # Qt delivers a Click on the first release of a double-click, then
        # another release after the double-click. The first Click still
        # runs at once; the double-click undoes a Play / Pause it caused,
        # and the trailing release is swallowed so it does not toggle again.
        self._swallow_next_release = False
        self._pause_before_click: bool | None = None
        self._click_toggled_pause = False

        # last time update seen, to tell a finished pass from a running one
        self._last_time = None

        # whether the end only starts the video over, as last told to the
        # player; None for not told yet. See _sync_end_mode
        self._told_end_is_loop: bool | None = None

        # how long the site a URL resolved on says the video is, to know its
        # chapters and SponsorBlock's segments by; and the ID SponsorBlock
        # knows a YouTube video by
        self._site_length_ms = 0
        self._youtube_id: str | None = None

        # what the seek bar was last told to mark
        self._seek_marks: tuple[SeekMark, ...] = ()

        # the picture switched off while the player is in the tray, to be
        # switched back on as it comes back; see set_video_decoding_stopped
        self._is_video_stopped_in_tray = False

        # shared with other cells, the bookmarks may change in any of them
        self._ctx.bookmarks.changed.connect(self.update_seek_marks)

        # Components
        self.overlay_hide_timer = QTimer(self)
        self.overlay_hide_timer.setSingleShot(True)
        self.overlay_hide_timer.timeout.connect(self.hide_overlay)

        self._in_progress_timer = QTimer(self)
        self._in_progress_timer.setSingleShot(True)
        self._in_progress_timer.setInterval(IN_PROGRESS_THRESHOLD_MS)
        self._in_progress_timer.timeout.connect(self.is_in_progress_change)

        self._seek_settle_timer = QTimer(self)
        self._seek_settle_timer.setSingleShot(True)
        self._seek_settle_timer.setInterval(SEEK_SETTLE_MS)

        # where the last seek was aimed, until the video is seen to get there;
        # the first time reported short of it; and how many more times it may
        # be made again. See _follow_seek
        self._seek_target: int | None = None
        self._seek_landed_at: int | None = None
        self._seek_retries = 0

        # the seek before the last, when the last was made before it landed
        self._seek_behind: int | None = None

        self.video_driver: VideoFrameVLC | None = None

        # before the resolver, which is wired to them as it is made
        self.status = StatusControl(self)
        self.bookmarker = Bookmarker(self)
        self.view = ViewControl(self)
        self.chapters = ChapterControl(self)
        self.sponsorblock = SponsorBlockControl(self)
        self.subtitles = SubtitleControl(self)
        self.subtitlecat = SubtitleCatControl(self)
        self.audio = AudioControl(self)
        self.loop = LoopControl(self)
        self.screenshot = ScreenshotControl(self)
        self.recovery = RecoveryControl(self)
        self.stream = StreamControl(self)
        self.navigation = NavigationControl(self)
        self.auto_rotate = AutoRotateControl(self)

        self.url_resolver = self.init_url_resolver()

        # the item playing has played since it was put in the cell: a
        # reload may yet bring it back, whatever it failed with
        self._has_item_played = False

        self._ctx.lists.waiting_progress.connect(self.status.on_waiting_progress)

        self.overlay = self.init_overlay()

        self.ui_setup()

        self.video_status.show()
        self.overlay.hide()

    def _driver_has_native_surface(self) -> bool:
        cls = self.video_driver_cls
        if isinstance(cls, partial):
            cls = cls.func
        return bool(getattr(cls, "is_native_surface", False))

    def init_video_driver(self) -> VideoFrameVLC:
        vlc_options = get_vlc_options(self.video_params)
        self._log.debug(f"vlc_options: {vlc_options}")

        video_driver = self.video_driver_cls(vlc_options=vlc_options, parent=self)

        qt_connect(
            (video_driver.video_ready, self.load_video_finish),
            (video_driver.picture_shown, self._picture_shown),
            (video_driver.view_followed, self.view.remember_followed),
            (video_driver.tracks_changed, self.audio.tracks_changed),
            (video_driver.chapters_changed, self.chapters.update),
            (video_driver.time_changed, self.time_changed),
            (video_driver.end_reached, self._end_reached),
            (video_driver.playback_status_changed, self.playback_status_changed),
            (video_driver.error, self.video_driver_error),
            (video_driver.crash, self.crash),
            (video_driver.update_status, self.status.on_driver_status),
            # Left connected when the driver is let go: a frame asked for
            # before a reload is still the one that was wanted, and a PNG
            # nobody receives would be left behind in the temp folder.
            (video_driver.screenshot_taken, self.screenshot.taken),
            (self.load_video, video_driver.load_video),
        )

        return video_driver

    def _ensure_video_driver(self) -> VideoFrameVLC:
        if self.video_driver is not None:
            return self.video_driver

        self.video_driver = self.init_video_driver()
        overlay_index = self.layout_main.indexOf(self.overlay)
        if overlay_index < 0:
            self.layout_main.addWidget(self.video_driver)
        else:
            self.layout_main.insertWidget(overlay_index, self.video_driver)

        # the frame's native window is made after the overlay's, and a child
        # overlay only shows over the video stacked above it
        if isinstance(self.overlay, OverlayBlockChild):
            self.overlay.raise_()

        self._hide_video_driver()
        return self.video_driver

    def _hide_video_driver(self):
        if self.video_driver is None:
            return

        # Don't hide VLC HW frame widget, otherwise first frame comes out glitchy and takes time to normalize
        # Happens only on Windows
        # Possibly related issue - short ~100-300ms "freeze-frame" lag before video starts actually playing
        # especially noticeable on streaming vids, also happens on Linux
        if env.IS_WINDOWS and self._driver_has_native_surface():
            return

        self.video_driver.hide()

    def _keep_pause_intent(self):
        """Write the latest pause request onto the video, so a reload or
        the next file still knows it after the driver is let go."""

        if self.video_params is None or self.video_params.is_stopped:
            return

        wanted = None
        if self._pending_pause is not None:
            wanted = self._pending_pause
        elif self._is_state_change_in_progress:
            wanted = self._pause_moving_to

        if wanted is None:
            return

        self._set_playback_state(
            VideoInitialState.PAUSED if wanted else VideoInitialState.PLAYING
        )

    def _destroy_video_driver(self):
        self._keep_pause_intent()
        self._is_state_change_in_progress = False
        self._pending_pause = None
        self._in_progress_timer.stop()

        # what SponsorBlock found is only marked again once something is
        # playing
        self.sponsorblock.forget_shown()

        # a seek made on it has nothing left to land on
        self._seek_target = None
        self._seek_behind = None

        self._release_video_driver()

        # whatever opens next brings chapters of its own, or none; and the
        # bookmarks are only marked once there is a length to mark them on
        self.chapters.clear()

    def _release_video_driver(self):
        if self.video_driver is None:
            return

        self.status.is_kept_for_picture = False

        self.load_video.disconnect()
        self.video_driver.video_ready.disconnect()
        self.video_driver.picture_shown.disconnect()
        self.video_driver.view_followed.disconnect()
        self.video_driver.time_changed.disconnect()
        self.video_driver.end_reached.disconnect()
        self.video_driver.playback_status_changed.disconnect()
        self.video_driver.error.disconnect()
        self.video_driver.crash.disconnect()
        self.video_driver.update_status.disconnect()

        old_driver = self.video_driver
        self.video_driver = None
        self._told_end_is_loop = None
        self.layout_main.removeWidget(old_driver)
        old_driver.hide()

        # A hardware window, gone, shows what was last painted under it.
        # This cell does not fill while a video is playing, so that paint
        # is the parent's. Single mode stretches the cell over the grid and
        # a normal-size window is not resized, so the grid is still what
        # was painted there. Fill the cell and paint the window before the
        # player is waited on. Not again after: the window is not painted
        # while the player is waited on, and the paint has to be there
        # already when its window goes. Left filled until the next surface
        # covers the cell (_start_load): clearing it here would paint the
        # parent. close() paints the parent for the same reason, once the
        # cell itself is hidden.
        if self.isVisible():
            self.setAutoFillBackground(True)
            self._repaint_released_cell()

        # not waited for: the release can need this thread to answer the
        # window messages sent it meanwhile; see async_release
        old_driver.cleanup_async(lambda: delete_later(old_driver))

    def _repaint_released_cell(self):
        self.repaint()
        # only single mode has the grid's old paint under this cell; in a
        # grid, painting the whole window can grey the other cells' pictures
        if not getattr(self._ctx, "is_single_mode", False):
            return
        window = self.window()
        if window is not self:
            window.repaint()

    def init_url_resolver(self):
        url_resolver = VideoURLResolver(parent=self)
        url_resolver.error.connect(self.network_error)
        url_resolver.url_resolved.connect(self.set_video_url)
        url_resolver.list_resolved.connect(self.navigation.link_was_a_list)
        url_resolver.resolving.connect(self.status.on_resolving)
        url_resolver.reading.connect(self.status.on_link_list_reading)
        url_resolver.failed.connect(self.status.resolve_failed)

        return url_resolver

    def reset_url_resolver(self):
        self.url_resolver.error.disconnect()
        self.url_resolver.url_resolved.disconnect()
        self.url_resolver.list_resolved.disconnect()

        self.url_resolver.cleanup()

        self.url_resolver = self.init_url_resolver()

    def reset(self, is_link_kept=False):
        """Ready the cell for a load begun afresh, its old player let go.

        is_link_kept: the link already resolved, its stream opened again.
        """

        self._is_error = False

        # shown while the old player is let go: where the load to come
        # starts, not how far the one before it got; a list read for it
        # is where it started already
        if self.status.load_stage is not LoadStage.LIST:
            if is_link_kept:
                self.status.show_opening()
            else:
                self.status.show_load_start()

        self.status.show("processing")

        self._destroy_video_driver()
        self.reset_url_resolver()

    def init_overlay(self):
        if not self._driver_has_native_surface():
            overlay = OverlayBlock(self)
        elif is_layered_child_supported():
            overlay = OverlayBlockChild(self)
        elif Settings().get("internal/fake_overlay_invisibility"):
            overlay = OverlayFakeInvisible(self)
        else:
            overlay = OverlayBlockFloating(self)

        if isinstance(overlay, OverlayBlockFloating):
            self.installEventFilter(overlay)

        qt_connect(
            (overlay.set_vid_pos, partial(self.manual_seek, "seek_percent")),
            (overlay.set_volume, self.audio.set_volume),
            (overlay.exit_clicked, self.close),
            (overlay.play_pause_clicked, self.play_pause),
            (overlay.mute_unmute_clicked, self.audio.mute_unmute),
            (overlay.bookmark_clicked, self.bookmarker.jump_to_marker),
            (overlay.bookmark_menu_requested, self.bookmarker.show_marker_menu),
            (overlay.list_place_clicked, self.navigation.show_list_window),
            (overlay.stop_clicked, self.stop_playback),
            (overlay.retry_clicked, self.reload),
            (overlay.next_clicked, self.recovery.skip_now),
            (overlay.details_clicked, self.status.show_error_details),
            (self.time_change, overlay.set_position),
            (self.volume_change, overlay.set_volume_position),
            (self.label_change, overlay.set_label),
            (self.list_place_change, overlay.set_list_place),
            (self.color_change, overlay.set_color),
            (self.loop_start_change, overlay.set_loop_start),
            (self.loop_end_change, overlay.set_loop_end),
            (self.seek_marks_change, overlay.set_seek_marks),
            (self.is_paused_change, overlay.set_is_paused),
            # what it shows is the cell's to say, stopped or not
            (self.is_stopped_change, self.status.sync_overlay_mode),
            (self.is_in_progress_change, overlay.set_is_in_progress),
            (self.is_muted_change, overlay.set_is_muted),
            (self.info_change, overlay.set_info_label),
            (self.is_active_change, overlay.set_is_active),
            (self.is_audio_present_change, overlay.set_volume_button_visible),
        )

        return overlay

    def ui_setup(self):
        self.setMouseTracking(True)

        if isinstance(self.overlay, OverlayBlockFloating):
            self.layout_main = QStackedLayoutFloating(self)
        else:
            self.layout_main = QStackedLayout(self)

        self.layout_main.setSpacing(0)
        self.layout_main.setContentsMargins(0, 0, 0, 0)
        self.layout_main.setStackingMode(QStackedLayout.StackAll)

        self.video_status = VideoStatus(parent=self, is_framed=True)
        self.video_status.setMouseTracking(True)
        self.video_status.setWindowFlags(Qt.WindowTransparentForInput)

        self.layout_main.addWidget(self.video_status)
        self.layout_main.addWidget(self.overlay)

        if type(self.overlay) is OverlayBlock:
            self.overlay.raise_()

    def crash(self, traceback_txt):
        raise PlayerException(traceback_txt)

    def cleanup_start(self):
        """Ask the video driver to release itself, without waiting for it.

        Closing a grid goes through here first so every pane starts releasing
        at once; the waiting happens later, in cleanup().
        """
        if self.video_driver is not None:
            self.video_driver.cleanup_start()

    def cleanup(self):
        self.overlay_hide_timer.stop()
        self._in_progress_timer.stop()
        self.stream.stop_adapting()
        self.auto_rotate.stop()
        self.recovery.stop()

        self._log.debug(f"{self.id}: cleaning up resolver")
        self.url_resolver.cleanup()

        self.sponsorblock.stop_listening()

        self.navigation.close()

        self._log.debug(f"{self.id}: cleaning up driver ")
        self._destroy_video_driver()

        self._log.debug(f"{self.id}: cleaning up done")

    def video_driver_error(self, error: str, vlc_lines: tuple[str, ...] = ()):
        # marked for translation where the player process says it, which
        # has no translator of its own
        message = translate("Video Error", error)

        self.status.last_error = self.status.player_error(message, vlc_lines)
        self.status.set_text(message)

        if not self.video_params.is_local_file:
            return self.network_error()

        return self.error()

    def error(self):
        self._is_error = True
        self._is_state_change_in_progress = False
        self.status.show("error")
        self.cleanup()
        self.recovery.schedule_skip()
        self.status.show_error_card()

    def network_error(self):
        if not self.recovery.is_reload_futile and self.recovery.schedule_retry():
            return

        tries = self.recovery.retries
        self.recovery.drop_retries()

        self._is_error = True
        self._is_state_change_in_progress = False
        self.status.show("network-error")
        self.cleanup()
        self.recovery.schedule_skip()
        self.status.show_error_card(tries)

    def _reload_if_alive(self):
        if sip.isdeleted(self) or self.video_params is None or self.is_closing:
            return

        self.reload()

    def reload(self):
        # a reload makes a new video surface, which closes an open menu
        if hold_while_menu_open(self, self._reload_if_alive):
            return

        self.recovery.stop_retry_countdown()
        self.stream.stop_adapting()

        self.is_live = False
        self._is_error = False
        self.streams = Streams()
        self._title = None
        self._default_title = None

        self.reset()

        video_params = self.video_params
        self.video_params = None

        self.set_video(video_params)

    def show_reloading(self):
        """Say it loads again, over the video, as a cell opening it afresh
        does at first, its player about to be let go for all of them to be
        opened again (VideoBlocksManager.reload_videos)."""

        if self.video_driver is None:
            return

        self._is_error = False
        self.status.show_load_start()
        self.status.show("processing")

    def release_player(self):
        """Let its player go, waiting until it has."""

        self._destroy_video_driver()

    def close_silently(self):
        self.close(notify=False)

    def close(self, notify=True):
        if self._is_closing:
            return

        self._is_closing = True

        self.bookmarker.close_manager()

        self.closing.emit()

        # what the cell looked like, for the bookmarks it leaves behind, if
        # each cell keeps its own, to be told apart by; and the list it
        # waited for no longer read for it
        if self.video_params is not None:
            self._ctx.lists.stop_waiting(self.video_params.id)
            self._ctx.bookmarks.remember_cell(
                self.video_params.id,
                self.title or self.video_params.uri_name,
                self.video_params.color.as_hex(),
            )

        self._log.debug(f"Closing video block {self.id}")

        if notify:
            self.about_to_close.emit(self.id)

        # off screen, and the window painted without it, before its player is
        # waited on (closeEvent): a hardware video's cell, once its player
        # lets go, shows what was painted there before its picture came, the
        # loading status, until the window is painted again
        if self.isVisible():
            self.hide()

            if self.parentWidget() is not None:
                self.parentWidget().repaint()

        super().close()

    def closeEvent(self, event) -> None:
        self.cleanup()
        event.accept()

    def wheelEvent(self, event):
        if self._ctx.is_disable_mouse_wheel_events:
            event.ignore()
            return

        if self._dispatch_mouse_action(event):
            # Accept so the event does not bubble to Player and re-trigger
            # the same mouse shortcut (e.g. open Settings twice).
            event.accept()
            return

        event.ignore()

    def mousePressEvent(self, event) -> None:
        if Settings().get("internal/fake_overlay_invisibility"):
            self.window().raise_()

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        # Overlay hide-on-timeout hides the overlay widget, so hover activity
        # never comes from overlay children. Restart the overlay from the cell
        # itself — including stopped tiles with no VLC widget.
        self.show_overlay()
        self._sync_title_tooltip(event.globalPos())
        event.ignore()

    def mouseReleaseEvent(self, event) -> None:
        if self._ctx.is_disable_mouse_click_events and not is_side_button(
            event.button()
        ):
            event.ignore()
            return

        if self._swallow_next_release is True:
            self._swallow_next_release = False
            event.accept()
            return

        pause_before = self.is_pause_wanted if self.video_params is not None else None
        click_is_play_pause = self._click_is_play_pause(event)

        if self._dispatch_mouse_action(event):
            self._pause_before_click = pause_before
            self._click_toggled_pause = click_is_play_pause
            event.accept()
            return

        event.ignore()

    def mouseDoubleClickEvent(self, event) -> None:
        if self._ctx.is_disable_mouse_click_events and not is_side_button(
            event.button()
        ):
            event.ignore()
            return

        # The first release of this double-click already ran Click. Undo a
        # Play / Pause it caused, and ignore the release that follows.
        self._swallow_next_release = True
        self._undo_click_play_pause()

        # On the title strip it is single mode for this cell, in or out,
        # whatever a double click on the picture is set to do.
        if event.button() == Qt.LeftButton and self.overlay.is_title_at(
            event.globalPos()
        ):
            self._ctx.commands.toggle_single_video_for(self)
            event.accept()
            return

        if self._dispatch_mouse_action(event):
            event.accept()
            return

        event.ignore()

    def _click_is_play_pause(self, event) -> bool:
        try:
            actions_manager = self._ctx.actions_manager
        except (AttributeError, KeyError):
            return False

        try:
            seq = MouseButtonSequence.from_event(event)
        except ValueError:
            return False

        return actions_manager.action_for_mouse_sequence(seq) == "Play / Pause"

    def _undo_click_play_pause(self):
        if not self._click_toggled_pause or self._pause_before_click is None:
            self._click_toggled_pause = False
            return

        wanted = self._pause_before_click
        self._click_toggled_pause = False
        self._pause_before_click = None

        if self.video_params is None or self.is_pause_wanted == wanted:
            return

        self.set_pause(wanted)
        self.sync_pause.emit(wanted)

    def _dispatch_mouse_action(self, event) -> bool:
        try:
            actions_manager = self._ctx.actions_manager
        except KeyError:
            return False
        return actions_manager.handle_mouse_event(event)

    def hideEvent(self, event):
        # The overlay of a hardware video is a window of its own, floating
        # or a child one, so hiding this cell does not hide it as far as Qt
        # knows. Always unmap it here — hide_overlay() is chrome-timeout
        # policy and is a no-op when overlays stay visible.
        self.overlay_hide_timer.stop()
        self.overlay.hide()
        self.setToolTip("")

    def paintEvent(self, event):
        super().paintEvent(event)
        self._paint_stopped_chrome()

    def _paint_stopped_chrome(self):
        if not self.is_stopped:
            return
        paint_solid_outline(self, is_active=self.is_active_shown)
        if self._drop_indicator == DropIndicator.NONE:
            paint_idle_disc(self)

    def minimumSizeHint(self):
        return QSize(0, 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_overlay_size_policy()
        self.stream.schedule_adapt()
        self.auto_rotate.on_resized()

    @property
    def is_overlay_fits(self) -> bool:
        return (
            self.width() >= CHROME_MIN_SIZE[0] and self.height() >= CHROME_MIN_SIZE[1]
        )

    def _apply_overlay_size_policy(self):
        if not self.is_overlay_fits:
            self.overlay_hide_timer.stop()
            self.overlay.hide()
            return

        if not self._ctx.is_overlay_hide_on_timeout:
            self.show_overlay()

    def showEvent(self, event):
        if not self._ctx.is_overlay_hide_on_timeout:
            self.show_overlay()

    def customEvent(self, event):
        if event.type() == OVERLAY_ACTIVITY_EVENT:
            self.show_overlay()

    @only_initialized
    @only_seekable
    def manual_seek(self, command, *args):
        # one that went nowhere leaves the others nothing to follow
        if attrgetter(command)(self)(*args) is False:
            return

        # a seek past the end is the end arriving early, and the end action
        # may have taken the player away with it -- stopped, closed, or left
        # loading the next file, with no position to report either way
        if not self.is_video_initialized:
            return

        if command in {"next_frame", "previous_frame"} and self.video_tracks:
            self.sync_paused.emit(True)

        self.sync_percent.emit(self.position)
        self.sync_time.emit(int(self.video_driver.length * self.position))

    @only_initialized
    @only_seekable
    def sync_others_percent(self):
        self.sync_percent_single.emit(self.position)

    @only_initialized
    @only_seekable
    def sync_others_time(self):
        self.sync_time_single.emit(int(self.video_driver.length * self.position))

    @only_initialized
    @only_seekable
    def seek_timecode(self):
        time_ms = QCustomSpinboxTimeInput.get_time_ms_int(
            self.parent(),
            translate("Dialog - Enter timecode", "Enter timecode", "Header"),
        )

        if time_ms is None:
            return

        self.manual_seek("seek", time_ms)

    def is_under_cursor(self):
        return self.rect().contains(self.mapFromGlobal(QCursor.pos()))

    @property
    def is_active(self):
        return self._is_active

    @is_active.setter
    def is_active(self, is_active):
        self._is_active = is_active

        self._update_chrome()

        if is_active and not self._ctx.is_show_overlay_border:
            return

        self.is_active_change.emit(is_active)

    def refresh_overlay_border(self):
        self.is_active_change.emit(self.is_active_shown)
        self._update_chrome()

    @property
    def is_active_shown(self) -> bool:
        """Whether the cell is marked as the active one: by the overlay's
        border over a video, by the frame over a cell with no picture."""

        return self._is_active and self._ctx.is_show_overlay_border

    def _update_chrome(self):
        """The frame painted again, of a cell with no picture."""

        if self.is_stopped:
            self.update()

        self.video_status.set_is_active(self.is_active_shown)

    @property
    def drag_data(self):
        """What a cell dragged says of itself; the list it plays from goes
        apart from it, see files.cell_mime_data."""

        return VideoBlockMime(
            id=self.id,
            video=self.video_params,
            bookmarks=list(self.bookmarks),
        )

    @property
    def size_tuple(self) -> tuple[int, int]:
        return self.size().width(), self.size().height()

    @property
    def is_video_initialized(self):
        if self.video_driver is None:
            return False

        return self.video_driver.is_video_initialized

    @property
    def is_local_file(self):
        return isinstance(self.video_params.uri, Path)

    @property
    def media_list(self) -> MediaList | None:
        """The list the cell plays from, None where it has none."""

        if self.video_params is None:
            return None

        return self._ctx.lists.get(self.video_params.list_id)

    @property
    def list_item(self) -> ListItem | None:
        """The item of its list the video playing is, None where it is not
        on it, or there is no list."""

        place = self.navigation.place()

        if place is None or not place.is_found:
            return None

        return self.media_list.items[place.index]

    @property
    def is_error(self) -> bool:
        """Failed, and showing why, rather than playing or loading."""

        return self._is_error

    @property
    def is_closing(self) -> bool:
        return self._is_closing

    @property
    def list_aspect_ratio(self) -> str:
        """The aspect ratio a channel list says to show the item playing in,
        shown where none is picked; empty for none."""

        item = self.list_item
        shape = None if item is None else item.shape

        return (shape and shape.aspect_ratio) or ""

    @property
    def list_crop_ratio(self) -> str:
        """The shape a channel list says to cut the item playing to, cut so
        where it is cut to no shape picked and by no margins; empty for
        none."""

        item = self.list_item
        shape = None if item is None else item.shape

        return (shape and shape.crop_ratio) or ""

    @property
    def shown_aspect_ratio(self) -> str:
        """The aspect ratio the video is shown in: the one picked, or its
        list's; empty for its own."""

        picked = self.video_params.aspect_ratio

        if picked == OWN_ASPECT_RATIO:
            return ""

        return picked or self.list_aspect_ratio

    @property
    def _item_headers(self) -> dict[str, str]:
        """What a channel list says to fetch the item playing with."""

        item = self.list_item
        headers = self.video_params.http_headers if item is None else item.http_headers

        return {} if headers is None else headers.as_dict()

    @property
    def is_navigable(self) -> bool:
        return self.media_list is not None or self.is_local_file

    def _uri_title(self, show_full_path: bool | None = None) -> str:
        """The name a file or a link starts with, before anyone names it."""

        if show_full_path is None:
            show_full_path = bool(
                PlaylistSettings().get("playlist/show_full_path_title")
            )

        return self.video_params.cell_title(full_path=show_full_path)

    def apply_full_path_title(self, show_full_path: bool | None = None) -> None:
        """The cell's name follows Show full path in cell title.

        A name the viewer gave it, a list item's name, and a page's title
        stay. Only a local file that is still going by its own name changes.
        """

        params = self.video_params
        if params is None or not params.is_local_file or self._default_title is None:
            return

        self._default_title = self._uri_title(show_full_path)

        if not self._custom_title:
            self.title = self._default_title

        self._sync_title_tooltip(QCursor.pos())

    def _sync_title_tooltip(self, global_pos) -> None:
        """The whole title, while the pointer is on it.

        The title lets the mouse through, so the tip is the cell's for that
        stretch, and gone anywhere else. It shows on software-overlay cells
        only: over a hardware video cell no tooltip shows (seen on Windows),
        and single mode is the way to see a long path in full.
        """

        label = self.overlay.label_text
        title = self.title or ""
        on_title = (
            bool(title)
            and label.isVisible()
            and label.rect().contains(label.mapFromGlobal(global_pos))
        )
        tip = title if on_title else ""

        if self.toolTip() != tip:
            self.setToolTip(tip)

    @property
    def _custom_title(self) -> str | None:
        """What the viewer named the video, if anything: the cell's own name,
        or for a cell that plays a list, the item's on the list."""

        if self.media_list is not None:
            item = self.list_item
            return None if item is None else item.title

        return self.video_params.title

    @property
    def youtube_id(self) -> str | None:
        """The YouTube video this URL turned out to be, once resolved."""

        return self._youtube_id

    @property
    def site_length_ms(self) -> int:
        """How long the site this URL resolved on says the video is, 0 for
        one it did not say of, or a file."""

        return self._site_length_ms

    @property
    def video_tracks(self):
        if self.video_driver is None or not self.is_video_initialized:
            return {}
        return self.video_driver.video_tracks

    @only_initialized
    def set_video_track(self, track_id):
        # only -1 says the sound was switched off; None says it has not been
        # read back, which is no reason to keep the picture
        if track_id == DISABLED_TRACK and isinstance(
            self.video_params.audio_selection, AudioDisabled
        ):
            self._ctx.commands.warning(
                translate("Warning", "Cannot disable both video & audio tracks")
            )
            return

        self.video_params.video_track_id = track_id
        self.video_driver.set_video_track(track_id)

    def set_video_decoding_stopped(self, is_stopped: bool) -> None:
        """Switch the picture off while the player is in the tray, and back on.

        The sound plays on, the picture is not decoded. Only the player is
        told: the video's own track stays as picked, and is what is saved.
        A paused video decodes nothing anyway and is left alone, as is one
        with no sound to play instead.
        """

        if not self.is_video_initialized or not self.video_tracks:
            self._is_video_stopped_in_tray = False
            return

        if is_stopped:
            if self._is_video_stopped_in_tray or self.video_params.is_paused:
                return

            if not self.audio.tracks or isinstance(
                self.video_params.audio_selection, AudioDisabled
            ):
                return

            if self.video_params.video_track_id == DISABLED_TRACK:
                return

            self._is_video_stopped_in_tray = True
            self.video_driver.set_video_track(DISABLED_TRACK)
            return

        if not self._is_video_stopped_in_tray:
            return

        self._is_video_stopped_in_tray = False

        track_id = self.video_params.video_track_id
        if track_id is None:
            track_id = min(self.video_tracks)

        self.video_driver.set_video_track(track_id)

        # Switched back on, the picture is decoded from wherever the stream
        # is, between key frames, and D3D11 hardware decoding of 10-bit HEVC
        # mostly never recovers from that ("hardware acceleration picture
        # allocation failed", black from then on). The same spot asked for
        # again starts it at a key frame. Paused while away, a video gets
        # the picture it has no other way to show that way too.
        if not self.is_live and self.time:
            self.video_driver.set_time(self.time)

    @property
    def video_id(self) -> str:
        return str(self.video_params.id)

    @property
    def title(self):
        return self._title

    @title.setter
    def title(self, title):
        self._title = title
        self.label_change.emit(self._title)

    @property
    def color(self):
        return self._color

    @color.setter
    def color(self, color):
        self._color = color
        self.color_change.emit(color)

    @property
    def time(self):
        return self.video_params.current_position

    @time.setter
    @only_initialized
    def time(self, time):
        if not self.is_live:
            self.video_params.current_position = time

        self.time_change.emit(time, self.video_driver.length)

    @property
    def position(self):
        if not self.time or not self.video_driver.length:
            return 0

        return self.time / self.video_driver.length

    @property
    def loop_start(self):
        if self.video_params.loop_start is None:
            return 0

        return self.video_params.loop_start

    @property
    def loop_end(self):
        if self.video_params.loop_end is None:
            length = 0
            if self.video_driver is not None:
                length = self.video_driver.length
            # No margin before the actual end: VLC wraps the input around on
            # its own, and a finished pass is caught after the fact
            return length

        return self.video_params.loop_end

    @property
    def is_end_a_loop(self) -> bool:
        """Whether reaching the end here only starts the video over again;
        see vlc_player.static.is_end_a_loop."""

        return is_end_a_loop(self.video_params)

    def set_drop_indicator(self, indicator: DropIndicator):
        self._drop_indicator = indicator
        opaque_drag = self._ctx.is_drag_ui and getattr(self.overlay, "is_opaque", False)
        # Unmap before clearing Shape; setMask on a mapped opaque window
        # flashes Window fill (default white) over the whole cell.
        if indicator == DropIndicator.NONE and opaque_drag:
            self.overlay.hide()
        self._sync_drop_chrome(indicator)
        self.overlay.set_drop_indicator(indicator)
        if self.is_stopped:
            self.update()
        if indicator != DropIndicator.NONE:
            self.overlay.show()
            self.overlay_hide_timer.stop()

    def _sync_drop_chrome(self, indicator: DropIndicator):
        """Over a cell with no picture, the drop target is the cell's own
        disc, as the stopped and the empty cells draw theirs, in place of
        what the cell says."""

        self.overlay.drop_indicator.set_chrome_colors(
            chrome_color_on_cell(self), self.palette().color(self.backgroundRole())
        )
        self.video_status.set_is_content_shown(indicator == DropIndicator.NONE)

    def set_drag_ui(self, is_drag_ui: bool):
        if is_drag_ui and getattr(self.overlay, "is_opaque", False):
            if self._drop_indicator == DropIndicator.NONE:
                self.overlay.hide()
        self.overlay.set_is_chrome_visible(not is_drag_ui)
        if self.is_stopped:
            self.update()
        if is_drag_ui:
            self.overlay_hide_timer.stop()
            return

        self.set_drop_indicator(DropIndicator.NONE)
        if self._ctx.is_disable_overlay:
            self.overlay_hide_timer.stop()
            self.overlay.hide()
            return
        if self._ctx.is_overlay_hide_on_timeout:
            self.overlay_hide_timer.stop()
            self.overlay.hide()
            return
        self.show_overlay()

    @property
    def is_stopped(self) -> bool:
        return bool(self.video_params and self.video_params.is_stopped)

    def _sync_cell_background(self) -> None:
        # HW vout is a native child. Filling this widget on expose paints
        # QPalette.Window (white) over the whole cell.
        fill = self.is_stopped
        self.setAttribute(Qt.WA_StyledBackground, fill)
        self.setAutoFillBackground(fill)

    @property
    def is_playable(self) -> bool:
        return self.is_video_initialized or self.is_stopped

    @property
    def is_loading(self) -> bool:
        return (
            not self.is_video_initialized and not self.is_stopped and not self._is_error
        )

    @property
    def is_stoppable(self) -> bool:
        """Playing, or on its way to: loading, reconnecting, or failed and
        about to go on to the next item of its list."""

        return self.video_params is not None and not self.is_stopped

    def show_overlay(self):
        # shown while loading too, and once it failed: for what it shows.
        # Kept in step even while it stays hidden: dragging shows it, and
        # its drop disc is solid over a cell with no picture, see-through
        # over a playing one
        self.status.sync_overlay_mode()
        if self._ctx.is_drag_ui or self._ctx.is_disable_overlay:
            return
        # Hardware overlays are windows of their own; do not remap them while
        # this cell is hidden (single-mode background, minimized, etc.).
        if not self.isVisible():
            return
        if not self.is_overlay_fits:
            return

        self.overlay.show()
        if self._ctx.is_overlay_hide_on_timeout:
            self.overlay_hide_timer.start(1000 * self._ctx.overlay_timeout)

    def hide_overlay(self):
        if self._ctx.is_drag_ui:
            return

        # it shows a selection to zoom to, or how to make one
        if self.view.is_zoom_ui():
            return

        if self._ctx.is_disable_overlay:
            self.overlay_hide_timer.stop()
            self.overlay.hide()
            self.setToolTip("")
            return

        # the List window plays in it: it stays in sight, marked
        if self.navigation.is_list_window_shown:
            return

        if not self._ctx.is_overlay_hide_on_timeout:
            return

        self.overlay.hide()
        self.setToolTip("")

    @only_initialized
    def time_changed(self, new_time):
        self._sync_end_mode()

        is_wrapped = self._is_loop_wrapped(new_time)

        self.time = new_time

        is_seek_on_its_way = self._follow_seek(new_time)

        if self.is_live:
            return

        if self.is_stopped:
            return

        # Where a seek has not got to yet says nothing about the loop. On a
        # stream it lands seconds short, as far back as a short video's wrap
        # would go, and short of a loop's start, from where it would be sent
        # back to land short again, over and over.
        if is_seek_on_its_way:
            return

        if is_wrapped:
            self._loop_wrapped()
            return

        # No length from VLC (an MJPEG, or a broken file) is not an end.
        # With no A-B marks, loop_end is that length, so every tick seeks
        # to 0, VLC refuses it, and the log fills.
        no_ab_marks = (
            self.video_params.loop_start is None and self.video_params.loop_end is None
        )
        if self.video_driver.length <= 0 and no_ab_marks:
            self.sponsorblock.skip_if_played_into()
            return

        # 100ms headspace for slow callbacks
        if self.time < self.loop_start - 100:
            self._seek_loop_start()

        elif self.time > self.loop_end:
            self.loop_end_action()

        else:
            self.sponsorblock.skip_if_played_into()

    def _is_loop_wrapped(self, new_time) -> bool:
        """Has the video begun another pass since the last time update?"""

        if self._seek_settle_timer.isActive():
            return False

        last_time, self._last_time = self._last_time, new_time

        return is_loop_wrapped(last_time, new_time, self.video_driver.length)

    def _follow_seek(self, new_time) -> bool:
        """Keep up with the last seek, True while the time is its doing.

        That is while it lands, and while it is made again after the stream
        turned it down, the time then being where the one before it went.
        """

        target = self._seek_target

        if target is None:
            return False

        rate = self.video_params.rate

        if self._seek_behind is not None and new_time != target:
            behind, self._seek_behind = self._seek_behind, None

            # the one before it repeated back, which says nothing yet
            if new_time == behind:
                self._seek_behind = behind
                return True

            # The first word since, and it is the one before landing. How far
            # that is from this one's aim cannot tell them apart on a short
            # video: every time there is near enough to be this one landing.
            is_behinds = seek_landing(new_time, behind, None, rate) is not (
                SeekLanding.ASTRAY
            )
            is_this_ones = seek_landing(new_time, target, None, rate) is (
                SeekLanding.ARRIVED
            )

            if is_behinds and not is_this_ones:
                return self._seek_again(new_time)

        landing = seek_landing(new_time, target, self._seek_landed_at, rate)

        if landing is SeekLanding.LANDING:
            if new_time != target and self._seek_landed_at is None:
                self._seek_landed_at = new_time
            return True

        if landing is SeekLanding.ASTRAY and self._seek_retries > 0:
            return self._seek_again(new_time)

        self._seek_target = None
        return False

    def _seek_again(self, new_time) -> bool:
        """Make the last seek again, the stream having turned it down."""

        self._seek_retries -= 1
        self._seek_landed_at = None

        self._log.debug(
            f"Seek to {self._seek_target} did not take, at {new_time} instead"
        )

        # not from in here: the driver would report the time from inside the
        # call, back into this one before it is done
        QTimer.singleShot(0, self._retry_seek)

        return True

    def _retry_seek(self):
        if self._seek_target is None or not self.is_video_initialized:
            return

        self._last_time = self._seek_target
        self._seek_settle_timer.start()

        self.video_driver.set_time(self._seek_target)

    @only_initialized
    def _end_reached(self):
        """The player has played the file to its very end and holds it there,
        its last picture on show: what the end calls for, before anything
        could play again (see vlc_player.player_base.END_HOLD_OPTION)."""

        # A loop since the file was opened to hold: the player starts it over
        # as soon as it hears so, see _sync_end_mode, and may have held it
        # before it did
        if self.is_end_a_loop:
            return

        self.loop_end_action()

    def _sync_end_mode(self):
        """Tell the player whether the end only starts the video over, when
        that changed since it was last told: the end action changed, or a
        loop's marks were set or reset, while the file plays. The player
        opened the file by what it was then, see
        vlc_player.player_base.END_LEAVE_LEAD_MS."""

        if self.video_driver is None or self.video_params is None:
            return

        is_loop = self.is_end_a_loop

        if is_loop == self._told_end_is_loop:
            return

        self._told_end_is_loop = is_loop
        self.video_driver.set_end_is_loop(is_loop)

    def _loop_wrapped(self):
        """The video wrapped around on its own, mind whatever is left to do."""

        is_plain_loop = (
            self.video_params.end_action == VideoEndAction.LOOP_FILE
            and self.video_params.loop_start is None
            and not self.video_params.is_start_random
        )

        # VLC has already looped it seamlessly, which is the whole point
        if is_plain_loop:
            return

        self.loop_end_action()

    def playback_status_changed(self, is_paused):
        self._is_state_change_in_progress = False
        self._in_progress_timer.stop()

        self._set_playback_state(
            VideoInitialState.PAUSED if is_paused else VideoInitialState.PLAYING
        )
        self._apply_pending_pause()

    def _apply_pending_pause(self):
        """Do the pause or play that arrived while the last one was in flight."""

        pending = self._pending_pause
        self._pending_pause = None
        if pending is None or self.video_params is None:
            return
        if pending != self.video_params.is_paused:
            self.set_pause(pending)

    def loop_end_action(self):
        # A loop start without an end is still a segment: start → EOF.
        if (
            self.video_params.loop_end is not None
            or self.video_params.loop_start is not None
        ):
            self._loop_to_start()
            return

        end_action = self.video_params.end_action

        if self._hold_end_for_bookmarks():
            return

        if self._step_at_end(end_action):
            return

        if end_action == VideoEndAction.LOOP_FILE:
            self._loop_to_start()
        elif end_action == VideoEndAction.PAUSE:
            self._pause_at_start()
        elif end_action == VideoEndAction.STOP:
            self.stop_playback()
        elif end_action == VideoEndAction.CLOSE:
            QTimer.singleShot(0, self.close)

    def _step_at_end(self, end_action: VideoEndAction) -> bool:
        """On to another file, or item of the list, if that is what the
        video does at its end; whether it went."""

        step = {
            VideoEndAction.NEXT_FILE: self.navigation.next,
            VideoEndAction.PREVIOUS_FILE: self.navigation.previous,
            VideoEndAction.SHUFFLE_FILE: self.navigation.shuffle,
        }.get(end_action)

        if step is None:
            return False

        step(is_end=True)

        return True

    def _loop_to_start(self):
        if self.video_params.is_start_random:
            self.seek_random(is_viewers=False)
        else:
            self._seek_loop_start()

    def _seek_loop_start(self):
        """Back to where a pass starts.

        Where a loop starts is the viewer's choice, a sponsor or not. Where
        the video starts is nobody's, and an intro there is skipped on every
        pass as it was on the first.
        """

        self.seek(self.loop_start, is_viewers=self.video_params.loop_start is not None)

    def _pause_at_start(self):
        self._seek_loop_start()
        self.set_pause(True)

    def _hold_end_for_bookmarks(self) -> bool:
        """Pause at the start in place of an end action that would take the
        video out of its cell, while its bookmarks are being edited, and say
        whether it did.

        The bookmarks manager, or a bookmark's name being typed or its
        colour picked, holds the video in its cell: closed, or another file
        put in its place, it would take the bookmarks being edited away with
        it. The end action is the same again on the next pass.
        """

        end_action = self.video_params.end_action

        if not self.bookmarker.is_editing or end_action not in LEAVING_END_ACTIONS:
            return False

        self._pause_at_start()

        self.bookmarker.tell_end_held(end_action)

        return True

    def stop_playback(self):
        # stopped from the menu as from its own Stop, nothing left to start
        # it again by itself: a reconnect counting down, a link still being
        # resolved, a list being read, the next item of its list (below)
        self.recovery.drop_retries()
        self.navigation.is_waiting_for_list_read = False

        if self.url_resolver is not None and self.url_resolver.is_busy:
            self.reset_url_resolver()

        self.navigation.cancel_steps()

        # one that failed, stopped, is a stopped one like any other: played
        # from there, not left on Try Again with its reason gone
        self._is_error = False

        # nor as far as it got loading: played again, its steps start afresh
        self.status.load_stage = None

        if self.video_params is not None:
            self._ctx.lists.stop_waiting(self.video_params.id)

            self.video_params.current_position = 0
            self.video_params.loop_start = None
            self.video_params.loop_end = None
            self.loop_start_change.emit(0)
            self.loop_end_change.emit(100.0)

        self._set_playback_state(VideoInitialState.STOPPED)

        # gone before the cell is painted as its player is let go
        self.video_status.hide()
        # letting the native window go while the menu is open closes it
        if hold_while_menu_open(self, self._stop_playback_if_alive):
            return
        self._destroy_video_driver()
        self.show_overlay()

    def _stop_playback_if_alive(self):
        if sip.isdeleted(self) or self.video_params is None or self.is_closing:
            return
        if not self.video_params.is_stopped:
            return
        self._destroy_video_driver()
        self.show_overlay()

    def _set_playback_state(self, state: VideoInitialState):
        if self.video_params is None:
            return
        if self.video_params.playback_state == state:
            # VLC's status may already match the model (the initial PLAYING
            # state comes from session defaults before any VLC callback, and
            # snapshots can overwrite the model before the callback lands).
            # Still sync the overlay so the play/pause button isn't stuck.
            self.is_paused_change.emit(self.video_params.is_paused)
            if state is VideoInitialState.STOPPED:
                self.is_stopped_change.emit(True)
                self.show_overlay()
            return

        self.video_params.playback_state = state
        self.is_paused_change.emit(self.video_params.is_paused)
        self.is_stopped_change.emit(self.is_stopped)
        was_filled = self.autoFillBackground()
        self._sync_cell_background()
        if self.is_stopped or was_filled:
            self.update()
        self.show_overlay()

    def apply_snapshot(self, snapshot: Video):
        if snapshot.uri != self.video_params.uri:
            self._apply_snapshot_of_another_file(snapshot)
            return

        # the snapshot's view is the one to show
        self.view.forget_view_to_follow()

        self.color = snapshot.color.as_hex()

        if snapshot.is_stopped:
            self._take_snapshot_params(snapshot)
            self._destroy_video_driver()
            self._present_stopped()
            return

        if not self.is_video_initialized:
            self._take_snapshot_params(snapshot)
            self._start_load()
            return

        if self.video_tracks and is_deinterlace_reload_needed(
            self.video_params, snapshot.deinterlace, snapshot.deinterlace_mode
        ):
            self._take_snapshot_params(snapshot)
            self.reload()
            return

        self.set_video_track(snapshot.video_track_id)
        self.audio.restore_selection(snapshot.audio_selection)

        self.audio.set_channel_mode(snapshot.audio_channel_mode)
        self.audio.set_delay(snapshot.audio_delay_ms, is_silent=True)

        self.subtitles.restore_selection(snapshot.subtitle_selection)
        self.subtitles.set_delay(snapshot.subtitle_delay_ms, is_silent=True)

        self.view.set_cell_view_mode(snapshot.cell_view_mode)
        self.view.set_aspect_ratio(snapshot.aspect_ratio, is_silent=True)
        self.set_deinterlace_params(snapshot.deinterlace, snapshot.deinterlace_mode)
        self.audio.set_muted(snapshot.is_muted)
        self.set_pause(snapshot.is_paused)
        self.view.set_scale(snapshot.scale, is_silent=True)
        self.view.set_zoom_to_cursor(snapshot.is_zoom_to_cursor)
        if snapshot.crop_ratio:
            self.view.set_crop_ratio(snapshot.crop_ratio, is_silent=True)
        else:
            self.view.set_crop(snapshot.crop, is_silent=True)
        self.view.set_anchor(snapshot.anchor)
        self.view.set_shift_past_edges(snapshot.is_shift_past_edges)
        self.view.set_shift(snapshot.shift, is_silent=True)
        self.audio.set_volume(snapshot.volume)

        self.seek(snapshot.current_position)
        self.loop.set_start_time(snapshot.loop_start)
        self.loop.set_end_time(snapshot.loop_end)
        self.set_rate(snapshot.rate, is_silent=True)

        self.stream.switch_quality(snapshot.stream_quality)
        self.stream.set_reload_timer(snapshot.auto_reload_timer_min)

        self._take_snapshot_params(snapshot)

    def adopt_defaults(self, update: dict):
        """Settings changed for new videos made this one's too, as asked in
        the Playlist window: by the field of its video, the values, checked.

        What shows is changed as it plays; what is only read when the video
        is opened has it opened again; the rest is read when next needed.
        """

        params = self.video_params

        # cut to a shape or by margins, never both: whichever was set
        if update.get("crop_ratio"):
            update = {**update, "crop": VideoCrop(0, 0, 0, 0)}
        elif "crop" in update:
            update = {**update, "crop_ratio": ""}

        # mute is 0%: the pair as one, whichever of them was set
        if {"is_muted", "volume"} & update.keys():
            is_muted, volume = mute_as_zero(
                update.get("is_muted", params.is_muted),
                update.get("volume", params.volume),
            )
            update = {**update, "is_muted": is_muted, "volume": volume}

        new = params.model_copy(update=update)

        if "color" in update:
            self.color = new.color.as_hex()

        if not self.is_video_initialized:
            self.video_params = new
            return

        if (
            is_reopen_needed(params, new)
            or new.transform != params.transform
            or (
                self.video_tracks
                and is_deinterlace_reload_needed(
                    params, new.deinterlace, new.deinterlace_mode
                )
            )
        ):
            self.video_params = new
            self.reload()
            return

        live = {
            "cell_view_mode": self.view.set_cell_view_mode,
            "aspect_ratio": lambda ratio: self.view.set_aspect_ratio(
                ratio, is_silent=True
            ),
            "is_muted": self.audio.set_muted,
            "volume": self.audio.set_volume,
            "audio_channel_mode": self.audio.set_channel_mode,
            "audio_selection": self.audio.restore_selection,
            "subtitle_selection": self.subtitles.restore_selection,
            "scale": lambda scale: self.view.set_scale(scale, is_silent=True),
            "is_zoom_to_cursor": self.view.set_zoom_to_cursor,
            # a shape or margins, whichever is the new one's: a crop comes
            # with its ratio, as above
            "crop_ratio": lambda ratio: (
                self.view.set_crop_ratio(ratio, is_silent=True)
                if ratio
                else self.view.set_crop(new.crop, is_silent=True)
            ),
            "anchor": self.view.set_anchor,
            "is_shift_past_edges": self.view.set_shift_past_edges,
            "rate": lambda rate: self.set_rate(rate, is_silent=True),
            "stream_quality": self.stream.switch_quality,
            "auto_reload_timer_min": self.stream.set_reload_timer,
            "aspect_filter": self.set_aspect_filter,
        }

        if {"deinterlace", "deinterlace_mode"} & update.keys():
            self.set_deinterlace_params(new.deinterlace, new.deinterlace_mode)

        for field in update:
            if field in live:
                live[field](getattr(new, field))

            # what a setter turned away, as one with no tracks to set it on
            setattr(self.video_params, field, getattr(new, field))

    def _take_snapshot_params(self, snapshot: Video):
        """The snapshot's video in place of the cell's, and named as it
        was then."""

        self.video_params = snapshot.model_copy()

        self.title = self._custom_title or self._default_title

    def _apply_snapshot_of_another_file(self, snapshot: Video):
        """Put the file the snapshot was taken of back in the cell, as the
        snapshot has it: the cell went on to another file since, the next
        on its list or in its folder."""

        self.bookmarker.close_manager()
        self.navigation.cancel_steps()

        self.view.forget_view_to_follow()
        self.navigation.held_item = None
        self._title = None
        self._default_title = None

        self.set_video(snapshot.model_copy())

    def _set_video_if_alive(self, video_params: Video):
        if sip.isdeleted(self) or self.is_closing:
            return

        self.set_video(video_params)

    def set_video(self, video_params: Video):
        # Putting another file in, or opening this one again, lets the
        # current player go and makes a new surface: held while the menu
        # is open, so the menu is not closed under the pointer.
        if hold_while_menu_open(
            self, lambda vp=video_params: self._set_video_if_alive(vp)
        ):
            return

        is_first_video = self.video_params is None
        is_reopen = is_reopen_needed(self.video_params, video_params)

        # another video in place of one waiting for its list: not read for it
        if not is_first_video and self.video_params.id != video_params.id:
            self._ctx.lists.stop_waiting(self.video_params.id)

        # a list the playlist does not have, as one edited by hand would
        if self._ctx.lists.get(video_params.list_id) is None:
            video_params.list_id = None
            video_params.list_index = None

        self.video_params = video_params

        if video_params.list_id is not None:
            self._ctx.lists.take_up(video_params.list_id)

        self.navigation.show_list_place()

        # known by its item from now on, the list read again at the latest
        # as the playlist opens
        self.navigation.held_item = self.list_item

        # a file's bookmarks left from when they were shared, if this is the
        # first cell to open it since
        self._ctx.bookmarks.claim(self.video_params.uri, self.video_params.id)

        # another video in the cell's place, or this one given to it again:
        # a reload of the one before still to come is not for it, and it
        # may be reloaded as many times as any; one that is reloaded comes
        # back here as the cell's first
        if not is_first_video:
            self.recovery.drop_retries()
            self._has_item_played = False

        # Shut down current video
        if not is_first_video or is_reopen:
            self.reset()

        if self.video_params.is_stopped and not self.is_video_initialized:
            self._present_stopped()
            return

        self._start_load()

    def _present_waiting(self):
        """The cell there at once, saying so while the list it is to play
        is read: a channel list from a provider can take a minute."""

        self._present_unloaded("processing", translate("Lists", "Reading the list…"))

        self.status.load_steps = (LoadStage.LIST, LoadStage.VIDEO)
        self.status.show_stage(LoadStage.LIST, translate("Lists", "Reading the list…"))

    def _present_gone_file(self):
        """The file the cell is on gone, and its list not read again to go
        on along: the cell says so."""

        self._is_error = True
        self._present_unloaded("error", translate("Lists", "File not found"))

    def _present_unloaded(self, status: str, text: str):
        self.status.show(status)
        self.status.set_text(text)

        if self._default_title is None:
            self._default_title = self._uri_title()

        self.title = self._custom_title or self._default_title
        self.color = self.video_params.color.as_hex()

    def _present_stopped(self):
        if self._default_title is None:
            self._default_title = self._uri_title()

        if self.title is None:
            self.title = self._custom_title or self._default_title

        self.color = self.video_params.color.as_hex()
        self.is_audio_present_change.emit(False)
        self.is_paused_change.emit(True)
        self.is_stopped_change.emit(True)
        self.video_status.hide()
        self._sync_cell_background()
        self.update()
        self.show_overlay()

    def _start_load_if_alive(self):
        """What a load held for the menu goes on with, the cell having been
        closed or changed meanwhile or not."""

        if sip.isdeleted(self) or self.video_params is None or self.is_closing:
            return

        self._start_load()

    def _start_load(self):
        # not while the context menu is open: the new video surface closes it;
        # see menu_deferral
        if hold_while_menu_open(self, self._start_load_if_alive):
            return

        # what went wrong before is behind it, but while it is tried again
        if self.recovery.retries == 0:
            self.status.last_error = None

        self.recovery.stop_skip_note()

        # named from the start, on the overlay shown while it loads: a link
        # by its file name until its page gives it a title
        if self._default_title is None:
            self._default_title = self._uri_title()

        if self.title is None:
            self.title = self._custom_title or self._default_title

        # a list still being read for it: nothing to load until it is
        if self._ctx.lists.is_waiting(self.video_params.id):
            self._present_waiting()
            return

        # saved with the playlist as it waited: read again
        if self.video_params.read_as_list:
            self._ctx.commands.read_for_cell(self.video_params)
            self._present_waiting()
            return

        self.navigation.is_waiting_for_list_read = False

        if self.navigation.is_list_file_gone:
            self.navigation.go_on_from_gone_file()
            return

        # Filled while the picture before this one was let go, so the grid
        # under it could not show through. Cleared only once this picture's
        # surface is on top: cleared sooner, the cell paints the parent.
        self._ensure_video_driver()
        driver = self.video_driver
        if (
            driver is not None
            and self._driver_has_native_surface()
            and self.isVisible()
        ):
            driver.setGeometry(self.rect())
            driver.show()
        self._sync_cell_background()

        # the list read for it, if it was, then the link, then the video
        was_listed = self.status.load_stage is LoadStage.LIST
        self.status.load_steps = (
            *((LoadStage.LIST,) if was_listed else ()),
            *((LoadStage.LINK,) if self.video_params.is_http_url else ()),
            LoadStage.VIDEO,
        )

        self.audio.take_file_for_load()
        self.subtitles.take_files_for_load()

        # the video may not be the one that was here, whatever else stays;
        # a URL is resolved again and brings the site's list back with it
        self.chapters.set_site_chapters(())
        self._site_length_ms = 0

        # and SponsorBlock is asked about it again, if it is one to ask about
        self._youtube_id = None
        self.sponsorblock.forget()

        # a file is never adaptive; a URL says so once its stream is picked
        self.stream.is_adaptive = False

        if self.video_params.is_http_url:
            self.status.show_resolving_link()
            self.url_resolver.resolve(self.video_params.uri, self._item_headers)
        else:
            self.status.show_opening()
            self.load_video.emit(
                MediaInput(
                    uri=str(self.video_params.uri),
                    is_live=False,
                    is_audio_only=False,
                    size=self.size_tuple,
                    video=self.video_params,
                    selected_audio_slave=self.audio.selected_slave_uri,
                    selected_subtitle_slaves=self.subtitles.selected_slave_uris,
                    list_aspect_ratio=self.list_aspect_ratio,
                    list_crop_ratio=self.list_crop_ratio,
                )
            )

    def _load_and_play(self):
        if self._is_error or self._is_state_change_in_progress:
            return

        self._is_state_change_in_progress = True
        self._pause_moving_to = False
        self._in_progress_timer.start()
        self._set_playback_state(VideoInitialState.PLAYING)
        self.status.show("processing")
        self._start_load()

    def set_video_url(self, video: ResolvedVideo):
        self._default_title = video.title

        if self._custom_title is None:
            self.title = video.title

        self.streams = video.streams
        self.is_live = video.is_live

        # kept, like the streams, through a switch of quality or of dub
        self.chapters.set_site_chapters(video.chapters)
        self._site_length_ms = video.duration_ms

        self._youtube_id = video.youtube_id
        self.sponsorblock.look_up()

        self.navigation.learn_item_details(video.details)

        self.stream.load_quality(self.video_params.stream_quality)

    def load_video_finish(self):
        # the video is playing, so whatever went wrong before is behind us
        self.recovery.note_played()
        self.status.last_error = None

        # a fresh player has no pass behind it to compare times against
        self._last_time = None

        # final verdict belongs to VLC
        self.is_live = self.video_driver.is_live

        if self._default_title is None:
            self._default_title = self._uri_title()

        if self.title is None:
            self.title = self._custom_title or self._default_title

        self.color = self.video_params.color.as_hex()

        self._has_item_played = True

        self.navigation.learn_item_length()

        self.audio.set_channel_mode(self.video_params.audio_channel_mode)
        self.audio.set_delay(self.video_params.audio_delay_ms, is_silent=True)

        self.audio.set_volume(self.video_params.volume)
        self.audio.set_muted(self.video_params.is_muted)

        self.loop.set_start_time(self.video_params.loop_start)
        self.loop.set_end_time(self.video_params.loop_end)
        self.set_rate(self.video_params.rate, is_silent=True)

        self.stream.set_reload_timer(self.video_params.auto_reload_timer_min)

        self.video_params.video_track_id = self.video_driver.cur_video_track_id

        # a fresh player shows the picture, loaded in the tray it is not to
        self._is_video_stopped_in_tray = False
        if getattr(self._ctx, "is_video_decoding_stopped", False):
            self.set_video_decoding_stopped(True)

        self.chapters.update()
        self.sponsorblock.update()

        self.is_audio_present_change.emit(bool(self.audio.tracks))

        self.audio.adopt_if_silent()

        # over the video until there is a picture of it to show instead
        self.status.is_kept_for_picture = self.video_driver.is_picture_pending
        if not self.status.is_kept_for_picture:
            self.video_status.hide()

        self.view.follow_synced()

        self.video_driver.show()
        self.is_stopped_change.emit(self.is_stopped)
        self.time_change.emit(self.time, self.video_driver.length)
        self.show_overlay()

        notice = self.navigation.take_notice()

        if notice is not None:
            self.info_change.emit(notice)

        self.video_driver.adjust_view()

        # a pause asked for while it was loading, or kept from the file
        # before this one, is sent now: VLC starts playing unless the
        # media input already said paused, and a request that arrived
        # after that input was sent would otherwise be lost
        self._apply_kept_pause()

        # turned to fit the cell, if it is to be: opened again for it
        self.auto_rotate.on_loaded()

    def _apply_kept_pause(self):
        if self.video_params is None or not self.is_video_initialized:
            return

        wanted = self.is_pause_wanted
        self._pending_pause = None

        if wanted:
            self._set_playback_state(VideoInitialState.PAUSED)
            self.video_driver.set_pause(True)
            return

        if self.video_params.is_paused and not self.video_params.is_stopped:
            self.set_pause(False)

    def _picture_shown(self):
        """Take the loading status off the video, now there is a picture.

        On Windows the status is a native window over the frame's, as made
        (seen in the window tree), so it keeps VLC's windows and their black
        out of sight until then. Unless it has been given something else to
        show since.

        The overlay is held back until then too: shown on the load, it sat
        over a loading status still counting, for up to as long as the
        picture takes (see FIRST_PICTURE_TIMEOUT_MS), a stream's longest.
        """
        if not self.status.is_kept_for_picture:
            return

        self.status.is_kept_for_picture = False

        self.video_status.hide()
        self.show_overlay()

    @only_with_video_tacks
    def set_transform(self, transform: VideoTransform):
        self.video_params.transform = transform

        # picked by hand: Rotate to fit leaves this file as it is
        self.auto_rotate.on_picked()

        self.reload()

    def rotate_step(self):
        """Turn the picture 90° clockwise from wherever it is now."""

        order = (
            VideoTransform.NONE,
            VideoTransform.ROTATE_90,
            VideoTransform.ROTATE_180,
            VideoTransform.ROTATE_270,
        )
        current = (
            self.video_params.transform if self.video_params else VideoTransform.NONE
        )
        try:
            nxt = order[(order.index(current) + 1) % len(order)]
        except ValueError:
            nxt = VideoTransform.ROTATE_90

        self.set_transform(nxt)

    @only_with_video_tacks
    def set_deinterlace(self, deinterlace: VideoDeinterlace):
        self.set_deinterlace_params(deinterlace, self.video_params.deinterlace_mode)

    @only_with_video_tacks
    def set_deinterlace_mode(self, mode: VideoDeinterlaceMode):
        # picking a mode is asking for it, as it is in VLC's own menu
        deinterlace = self.video_params.deinterlace
        if deinterlace == VideoDeinterlace.OFF:
            deinterlace = VideoDeinterlace.ON

        self.set_deinterlace_params(deinterlace, mode)

    @only_with_video_tacks
    def set_deinterlace_params(
        self, deinterlace: VideoDeinterlace, mode: VideoDeinterlaceMode
    ):
        is_reload_needed = is_deinterlace_reload_needed(
            self.video_params, deinterlace, mode
        )

        self.video_params.deinterlace = deinterlace
        self.video_params.deinterlace_mode = mode

        if is_reload_needed:
            self.reload()
        else:
            self.video_driver.set_deinterlace(deinterlace, mode)

    @property
    def seek_marks(self) -> tuple[SeekMark, ...]:
        """What the seek bar marks, as last told by seek_marks_change."""

        return self._seek_marks

    def update_seek_marks(self):
        """Tell the seek bar what to mark: chapters, SponsorBlock's, and the
        viewer's bookmarks."""

        chapters = (
            SeekMark(
                time_ms=chapter.start_ms,
                label=self.chapters.name(index),
                kind=SeekMarkKind.CHAPTER,
            )
            for index, chapter in enumerate(self.chapters.all)
        )

        segments = (
            segment_mark(segment) for segment in self.sponsorblock.shown_segments
        )

        bookmarks = ()
        if self.is_video_initialized and not self.is_live:
            bookmarks = self.bookmarker.marks(self.video_driver.length)

        marks = (*chapters, *segments, *bookmarks)

        if marks == self._seek_marks:
            return

        self._seek_marks = marks

        self.seek_marks_change.emit(marks)

    # the viewer's bookmarks; what is done with them is the Bookmarker's

    @property
    def bookmarks(self) -> tuple[Bookmark, ...]:
        if self.video_params is None:
            return ()

        return self._ctx.bookmarks.get(self.video_params.uri, self.video_params.id)

    @only_seekable
    def set_end_action(self, end_action: VideoEndAction):
        self.navigation.cancel_steps()

        self.video_params.end_action = end_action

        # at once, not at the next time report: it may be paused at its end
        self._sync_end_mode()

    @property
    def aspect_filter(self):
        """What this cell does with a file of the other orientation (T8a):
        the one a playlist from before kept in the cell profile, else its
        video's, which starts as the default (video_defaults/aspect_filter)."""

        from gridplayer.models.cell_profile import effective

        if self.video_params is None:
            from gridplayer.params.static import AspectFilter

            return AspectFilter.OFF

        profile = self._ctx.commands.cell_profile(self.video_params.id)
        return effective(profile, "aspect_filter", self.video_params.aspect_filter)

    def set_aspect_filter(self, mode):
        if self.video_params is None:
            return

        self.video_params.aspect_filter = mode

        # the profile's, from a playlist saved before, would still win
        profile = self._ctx.commands.cell_profile(self.video_params.id)
        if profile is not None and profile.aspect_filter is not None:
            self._ctx.commands.set_cell_profile_field(
                self.video_params.id, "aspect_filter", None
            )

    def set_media_kind(self, kind):
        """Pictures, videos or both for the files the cell goes on to."""

        if self.video_params is None:
            return

        self.navigation.cancel_steps()

        self.video_params.media_kind = kind

    def set_slide_duration(self, seconds: int):
        """How long a picture shows; the one showing is shown again for it."""

        if self.video_params is None or self.video_params.slide_duration_sec == seconds:
            return

        self.video_params.slide_duration_sec = seconds

        if (
            self.is_video_initialized
            and self.video_params.is_local_file
            and is_image_name(self.video_params.uri.name)
        ):
            self.reload()

    @only_seekable
    def toggle_loop_file(self):
        """Shift+L: Loop This File, and back to the end action from before."""

        from gridplayer.params.settings_fields.choices import end_actions

        params = self.video_params
        if params.end_action == VideoEndAction.LOOP_FILE:
            before = params.end_action_before_loop
            if before is None:
                # set from the menu, nothing to go back to: still say so
                self.info_change.emit(translate("Loop", "Loop file: on"))
                return
            self.set_end_action(before)
            params.end_action_before_loop = None
            self.info_change.emit(
                translate("Loop", "Loop file: off (back to {ACTION})").format(
                    ACTION=end_actions().get(before, before.value).lower()
                )
            )
            return

        params.end_action_before_loop = params.end_action
        self.set_end_action(VideoEndAction.LOOP_FILE)
        self.info_change.emit(translate("Loop", "Loop file: on"))

    @only_initialized
    @only_seekable
    def seek_shift_percent(self, shift_percent):
        seek_ms = int(shift_percent / 100 * self.video_driver.length)

        self.seek_shift_ms(seek_ms)

    @only_initialized
    @only_seekable
    def seek_shift_ms(self, seek_ms):
        seek_stretch = self.loop_end - self.loop_start

        if seek_ms > 0 and self.time + seek_ms > self.loop_end:
            # Seeking past the end is the end arriving early, and a video that
            # is meant to move on when it gets there should move on here too.
            # Only where the end just starts the video over does the seek
            # carry on into the next pass, which is what keeps wheeling
            # through a looping video continuous.
            if not self.is_end_a_loop:
                self.loop_end_action()
                return

            rest = self.loop_end - self.time
            seek_set = seek_ms - rest
            seek_set = seek_set - (seek_set // seek_stretch) * seek_stretch

            new_time = self.loop_start + seek_set

        elif seek_ms < 0 and self.time + seek_ms < self.loop_start:
            seek_ms *= -1

            rest = self.time - self.loop_start
            seek_set = seek_ms - rest
            seek_set = seek_set - (seek_set // seek_stretch) * seek_stretch

            new_time = self.loop_end - seek_set

        else:
            new_time = self.time + seek_ms

        self.seek(new_time)

    @only_initialized
    @only_seekable
    def seek_step(self, slot, direction):
        """Seek by one of the playlist's steps, "short", "medium" or "long",
        forwards (direction 1) or back (-1)."""

        self.seek_shift_ms(direction * seek_step_ms(slot))

    @only_initialized
    @only_seekable
    def seek_random(self, is_viewers=True):
        random_ms = random.randint(self.loop_start, self.loop_end)

        self.seek(random_ms, is_viewers=is_viewers)

    @only_initialized
    @only_seekable
    def seek_percent(self, percent):
        seek_ms = int(percent * self.video_driver.length)

        self.seek(seek_ms)

    @only_initialized
    @only_seekable
    def seek(self, seek_ms, is_viewers=True):
        """Go to a time, for the viewer or for the player itself.

        A stretch to be skipped that a seek of the viewer's lands in is left
        to play, the viewer having gone there. One the player lands in, going
        round to the start or past another, is skipped as it would be if it
        were played into.
        """

        if seek_ms < self.loop_start or seek_ms > self.loop_end:
            seek_ms = self.loop_start

        # the viewer going back into the video stays in it, whatever file
        # its end was looking for
        if is_viewers:
            self.navigation.cancel_steps()

        # Marked before the seek is made, not after: the single process
        # drivers call libVLC on this very thread, and it reports the new time
        # from inside that call. Marked afterwards, a seek that moves the time
        # backwards -- wheeling past the end lands back at the start -- reads
        # as a finished pass, and the end action then stops the player from
        # inside libVLC, which deadlocks against the seek it is still making.
        self._last_time = seek_ms
        self._seek_settle_timer.start()

        # made before the one before it has landed, while the stream is still
        # restarting for that one, it is likely to be turned down
        is_behind = self._seek_target is not None and self._seek_landed_at is None
        behind = self._seek_target

        self._seek_target = seek_ms
        self._seek_landed_at = None

        # one that close to the end can run into it before it is seen to
        # arrive, which is no sign of it having been turned down
        is_near_end = self.video_driver.length - seek_ms <= SEEK_ARRIVAL_MS
        self._seek_retries = (
            SEEK_RETRIES if self.stream.is_adaptive and not is_near_end else 0
        )
        self._seek_behind = behind if is_behind and self._seek_retries else None

        self.sponsorblock.note_seek(seek_ms, is_viewers)

        self.time = seek_ms
        self.video_driver.set_time(seek_ms)

    @property
    def arriving_time(self) -> int:
        """Where the video is, a seek still on its way counting as there already.

        Read off the time alone, a seek on a stream sits short of where it
        was aimed for a second or so: a jump to a chapter reads as still in
        the one before, so a press of next jumps to the same one again.
        """

        return arriving_time(self.time, self._seek_target)

    @property
    def is_seek_on_its_way(self) -> bool:
        """Whether the last seek has yet to be seen to land."""

        return self._seek_target is not None

    @only_with_video_tacks
    @only_seekable
    @only_initialized
    def next_frame(self):
        self.step_frame(1)

    @only_with_video_tacks
    @only_seekable
    @only_initialized
    def previous_frame(self):
        self.step_frame(-1)

    @only_with_video_tacks
    @only_seekable
    @only_initialized
    def step_frame(self, frames):
        if not self.video_params.is_paused:
            self.set_pause(True)
            return

        ms_per_frame = self.video_driver.get_ms_per_frame()

        # Counted from the frame the video is on rather than added to the
        # time it reports, so that steps rounded to whole milliseconds cannot
        # pile up their leftovers until a press lands back on the frame it
        # started from. The seek aims at the middle of the frame it wants,
        # since a whole millisecond lands on either side of a frame's edge.
        frame_no = int(self.time // ms_per_frame)
        new_time = round((frame_no + frames + 0.5) * ms_per_frame)

        self.seek_shift_ms(new_time - self.time)

    def manual_view(self, command, *args):
        """Zoom or move the picture as the viewer asked, for the others to
        follow where their views are synced (see VideoBlocksManager).

        The view as it then is, even where the command left it as it was:
        the others come to show what this one does, from wherever they are.
        What the command gives back goes back (see ViewControl.pan_by).
        """

        result = attrgetter(command)(self)(*args)

        synced = self.view.synced()

        if synced is not None:
            self.sync_view.emit(synced)

        return result

    def manual_rate(self, command):
        """Change the speed as the viewer asked, for the others to follow
        where speeds are synced (see VideoBlocksManager)."""

        attrgetter(command)(self)()

        if self.is_video_initialized and not self.is_live:
            self.sync_rate.emit(self.video_params.rate)

    def follow_rate(self, rate: float):
        """Play at another video's speed, quietly. One that is not playing
        yet plays at it once it is."""

        if self.is_live:
            return

        self.video_params.rate = rate

        self.set_rate(rate, is_silent=True)

    @only_initialized
    @only_seekable
    def rate_increase(self):
        # 5% a press, rounded so the steps do not drift (1.05, not 1.0500001)
        self.video_params.rate = min(
            round(self.video_params.rate + RATE_STEP, 2), MAX_RATE
        )

        self.set_rate(self.video_params.rate)

    @only_initialized
    @only_seekable
    def rate_decrease(self):
        self.video_params.rate = max(
            round(self.video_params.rate - RATE_STEP, 2), MIN_RATE
        )

        self.set_rate(self.video_params.rate)

    @only_initialized
    @only_seekable
    def rate_reset(self):
        self.set_rate(1.0)

    @only_initialized
    @only_seekable
    def set_rate(self, rate, is_silent=False):
        self.video_params.rate = rate

        self.video_driver.set_playback_rate(rate)

        if not is_silent:
            self.info_change.emit(f"Speed: {rate}")

    @property
    def is_pause_wanted(self) -> bool:
        """Paused or not, as the latest request has it.

        While VLC has not confirmed, that is the request, not the state
        it last reported. Single mode uses this so a cell still on its
        way to playing is paused with the others.
        """

        if self._pending_pause is not None:
            return self._pending_pause
        if self._is_state_change_in_progress:
            return self._pause_moving_to
        if self.video_params is None:
            return True
        return self.video_params.is_paused

    def set_pause(self, paused):
        # Kept until this change lands. Dropping it is how a hidden cell
        # plays on when single mode is left and entered again at once.
        if self._is_state_change_in_progress:
            self._pending_pause = paused
            return

        if not self.is_video_initialized:
            if self.video_params is None:
                return

            if self.video_params.is_stopped:
                if not paused:
                    self._load_and_play()
                return

            # Still loading, resolving, or waiting for its list: keep the
            # request. Dropping a pause here is how Space, then Single
            # Mode, leaves a background cell playing once it is ready.
            self._pending_pause = paused
            self._set_playback_state(
                VideoInitialState.PAUSED if paused else VideoInitialState.PLAYING
            )
            if not paused and self.video_driver is None:
                self._start_load()
            return

        if self.video_params.is_paused == paused:
            return

        self._is_state_change_in_progress = True
        self._pause_moving_to = paused
        self._in_progress_timer.start()

        self.video_driver.set_pause(paused)

    def play_pause(self):
        """Play or pause as the viewer asked, the others following where
        playing and pausing is synced (see VideoBlocksManager)."""

        if self._is_state_change_in_progress:
            return

        is_paused = not self.video_params.is_paused

        self.set_pause(is_paused)

        self.sync_pause.emit(is_paused)

    def rename(self):
        cur_title = self.title

        new_data = QVideoRenameDialog.get_edits(
            parent=self.parent(),
            title=translate("Dialog - Rename video", "Rename video", "Header"),
            orig_title=self._default_title,
            cur_title=cur_title,
            cur_color=self.video_params.color.as_rgb_tuple(),
        )

        if new_data is None:
            return

        new_name, new_color = new_data

        self.video_params.color = Color(new_color)

        custom_title = None if new_name == self._default_title else new_name

        item = self.list_item

        # on a list, the item is what is named, for every cell playing it;
        # its name left be where only the color was changed, the name
        # the list gave it the list's still
        if self.media_list is not None and item is not None:
            if new_name != cur_title:
                self._ctx.lists.rename_item(
                    self.video_params.list_id, item.key, custom_title
                )
        else:
            self.video_params.title = custom_title

        self.title = new_name
        self.color = self.video_params.color.as_hex()
