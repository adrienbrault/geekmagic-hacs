"""Send All Views: every assigned view in the SmallTV Pro's picture album.

The stock Pro firmware reports no taps, but its Picture app shows the next
picture of the album on one. The dashboard is a single file there, so there
is nothing to browse. With Send All Views on, the views that are not on
screen sit next to ``dashboard.jpg`` as ``dashboard_view_<n>``, and:

- View Cycling runs on the device, as the album's slideshow. The Picture app
  only repaints an overwritten picture when it loads it again, which the
  slideshow does on every turn, so each view shows its latest upload.
- With View Cycling off, the dashboard is selected again when it has a new
  frame, at most once per ``RESELECT_INTERVAL``: selecting also ends
  whatever someone was browsing.
- The device doesn't say which picture is up, so the preview shows them all.

Part of the coordinator, split out to keep its update cycle readable: it
reads the coordinator's screen, mode and push state directly.
"""

# ruff: noqa: SLF001

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING

from homeassistant.helpers.event import async_call_later

from .const import CONF_SCREEN_CYCLE_INTERVAL, CONF_SEND_ALL_VIEWS, CONF_SKIPPED_VIEWS
from .frame import FrameInputs, resolve_display_context
from .renderer import compose_overview
from .view import layout_widgets

if TYPE_CHECKING:
    from datetime import datetime

    from homeassistant.core import CALLBACK_TYPE, HomeAssistant

    from .coordinator import GeekMagicCoordinator
    from .models import DeviceFile

_LOGGER = logging.getLogger(__name__)

# The album's other views are named this plus their screen number. Only files
# with this prefix are ever deleted by Send All Views.
VIEW_PREFIX = "dashboard_view_"
# The other views follow the refresh interval, at most this often: each one
# that changed is a flash write.
SYNC_INTERVAL = 60  # seconds
RESELECT_INTERVAL = 60  # seconds
# Slack on deadlines, so a few ms of timer jitter doesn't skip a turn
SLACK = 0.5  # seconds


class AlbumViews:
    """Keep a Pro's picture album holding every assigned view."""

    def __init__(self, hass: HomeAssistant, coordinator: GeekMagicCoordinator) -> None:
        """Initialize empty album state."""
        self._hass = hass
        self._coordinator = coordinator
        # Their own inputs: gathering them never drops what the view on
        # screen falls back on.
        self.inputs = FrameInputs(hass)
        self._uploaded: dict[str, bytes] = {}  # filename -> what it holds
        # (push epoch, screen shown, monotonic time) of the last full sync
        self._synced: tuple[int, int, float] | None = None
        self._cleanup_pending = False
        # What the album was last told to play: ("slideshow", ...) or
        # ("dashboard", ...), with what it depended on
        self._playback: tuple[object, ...] | None = None
        self._selected_at = 0.0
        self._repaint_due = False
        self._dashboard_filename = "dashboard.jpg"
        self._seen_selection = 0  # view_selection_serial already shown
        # A view someone picked keeps the screen for one cycle interval
        self._hold_until = 0.0
        self._resume: CALLBACK_TYPE | None = None
        # The preview: PNG of each view as the device has it, by screen
        self._pngs: dict[int, bytes] = {}
        self._overview_of: tuple[bytes, ...] | None = None

    @property
    def enabled(self) -> bool:
        """Whether every assigned view is sent to the device."""
        c = self._coordinator
        return (
            bool(c.options.get(CONF_SEND_ALL_VIEWS))
            and c.device.capabilities.supports_send_all_views
        )

    @property
    def cycle_interval(self) -> int:
        """Seconds per view while the device's slideshow runs, else 0."""
        if (
            not self.enabled
            or self._coordinator.display_mode != "custom"
            or self._playback is None
            or self._playback[0] != "slideshow"
        ):
            return 0
        return self._slideshow_interval()

    def is_holding(self) -> bool:
        """Whether a picked view or timed hold is currently pausing the slideshow."""
        c = self._coordinator
        return (
            self._seen_selection != c.view_selection_serial
            or time.monotonic() < self._hold_until
            or bool(c.held_view_id)
        )

    def options_changed(self, changed: set[str], enabled: bool) -> None:
        """Note option changes that the album has to follow."""
        if CONF_SKIPPED_VIEWS in changed:
            self._synced = None
        if CONF_SEND_ALL_VIEWS in changed:
            self._cleanup_pending = not enabled
            self._overview_of = None
            self.cancel()

    def dashboard_pushed(self, filename: str) -> None:
        """The dashboard was overwritten: the Picture app needs to load it again."""
        self._dashboard_filename = filename
        self._repaint_due = True

    def cancel(self) -> None:
        """Cancel the timer that lets the slideshow go on."""
        if self._resume is not None:
            self._resume()
            self._resume = None

    async def async_update(self, dashboard_png: bytes) -> bytes | None:
        """Bring the album up to date after the dashboard was pushed.

        Returns the new preview (every view in one picture) when it changed.
        Best effort: the view on screen is already pushed, so a failure only
        leaves the others as they were until the next update.
        """
        c = self._coordinator
        if c.display_mode != "custom" or not c.is_active:
            return None
        if not self.enabled:
            if self._cleanup_pending:
                try:
                    await self._async_remove()
                except Exception as err:
                    _LOGGER.debug("Could not remove the views from the album: %s", err)
            return None
        try:
            await self._async_apply_playback()
        except Exception as err:
            _LOGGER.debug("Could not set what the album plays: %s", err)
        try:
            if self._sync_due():
                await self._async_upload()
        except Exception as err:
            _LOGGER.debug("Could not update the album's views: %s", err)

        views = {**self._pngs, c.current_screen: dashboard_png}
        pngs = tuple(views[index] for index in sorted(views))
        if pngs == self._overview_of:
            return None
        self._overview_of = pngs
        return await self._hass.async_add_executor_job(compose_overview, pngs)

    def _slideshow_interval(self) -> int:
        c = self._coordinator
        interval = int(c.options.get(CONF_SCREEN_CYCLE_INTERVAL, 0))
        return interval if interval > 0 and c._has_cycle() else 0

    def _sync_due(self) -> bool:
        """After a change (an invalidated push, another view on screen), else on time."""
        if self._synced is None:
            return True
        epoch, screen, synced_at = self._synced
        c = self._coordinator
        if epoch != c._push_epoch or screen != c.current_screen:
            return True
        return time.monotonic() - synced_at >= SYNC_INTERVAL - SLACK

    async def _async_apply_playback(self) -> None:
        """Run the slideshow, or select the dashboard when it can't wait.

        A notification, a timed ``show_view`` and a view someone picked
        select the dashboard; a picked view keeps the screen for one cycle
        interval, as it does when Home Assistant does the cycling.
        """
        c = self._coordinator
        interval = self._slideshow_interval()
        picked = self._seen_selection != c.view_selection_serial
        notified = c._notification.is_active(time.monotonic())
        async with c._device_mode_lock:
            if c.display_mode != "custom" or not c.is_active:
                return
            waiting = time.monotonic() < self._hold_until
            if interval and not (picked or waiting or notified or c.held_view_id):
                slideshow = ("slideshow", interval, c._push_epoch)
                if slideshow != self._playback:
                    await c.device.set_album_display(interval=interval, gif_loop=None)
                    self._playback = slideshow
                return

            dashboard = ("dashboard", c.current_screen, notified, c._push_epoch)
            rested = time.monotonic() - self._selected_at >= RESELECT_INTERVAL
            if dashboard == self._playback and not (self._repaint_due and rested):
                return
            await c.device.select_album_image(self._dashboard_filename)
            self._playback = dashboard
            self._selected_at = time.monotonic()
            self._repaint_due = False
            self._seen_selection = c.view_selection_serial
            if picked and interval and not c.held_view_id:
                self.cancel()
                self._hold_until = time.monotonic() + interval
                self._resume = async_call_later(self._hass, interval + SLACK, self._async_resume)

    async def async_resume_slideshow(self) -> None:
        """Resume the device slideshow after a hold or picked-view interval ends."""
        self._resume = None
        if not self.enabled:
            return
        try:
            await self._async_apply_playback()
        except Exception as err:
            _LOGGER.debug("Could not resume the album's slideshow: %s", err)
        self._coordinator.async_update_listeners()

    async def _async_resume(self, _now: datetime) -> None:
        """The picked view had its interval: cycle on."""
        await self.async_resume_slideshow()

    async def _async_upload(self) -> None:
        """Render the views not on screen and upload the ones that changed."""
        c = self._coordinator
        epoch, shown = c._push_epoch, c.current_screen

        def superseded() -> bool:
            return (
                epoch != c._push_epoch
                or shown != c.current_screen
                or c.display_mode != "custom"
                or not c.is_active
            )

        # The listing decides, not our memory: a file the device lost is
        # uploaded again.
        files = await c.device.get_pro_image_files()
        present = {file.name for file in files}
        self.inputs.display = resolve_display_context(self._hass, c.config_entry)
        slideshow = self._slideshow_interval() > 0
        wanted: set[str] = set()
        pngs: dict[int, bytes] = {}
        for index, layout in enumerate(list(c._layouts)):
            # A slideshow skips what View Cycling skips
            if index == shown or (slideshow and not c._cycles(index)):
                continue
            await self.inputs.async_gather(layout_widgets(layout))
            payload, pngs[index], filename = await self._hass.async_add_executor_job(
                c.render_album_view, layout, self.inputs, f"{VIEW_PREFIX}{index + 1}"
            )
            wanted.add(filename)
            if filename in present and self._uploaded.get(filename) == payload:
                continue
            async with c._device_mode_lock:
                if superseded():
                    return
                self._uploaded.pop(filename, None)
                await c.device.upload(payload, filename)
                self._uploaded[filename] = payload

        async with c._device_mode_lock:
            if superseded():
                return
            await self._async_delete(files, keep=wanted)
            self._synced = (epoch, shown, time.monotonic())
            self._pngs = pngs

    async def _async_remove(self) -> None:
        """Take the views out of the album after Send All Views went off."""
        c = self._coordinator
        async with c._device_mode_lock:
            await self._async_delete(await c.device.get_pro_image_files(), keep=set())
            # Back to what a single managed dashboard runs on
            await c.device.set_album_display(gif_loop=None)
            self._synced = None
            self._playback = None
            self._pngs = {}
            self._overview_of = None
            self._cleanup_pending = False

    async def _async_delete(self, files: list[DeviceFile], keep: set[str]) -> None:
        """Delete our own view files that are not in ``keep``, nobody else's."""
        for file in files:
            if file.name.startswith(VIEW_PREFIX) and file.name not in keep:
                await self._coordinator.device.delete_file(file.path)
                self._uploaded.pop(file.name, None)
