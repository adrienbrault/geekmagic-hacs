"""Data update coordinator for GeekMagic integration."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.const import __version__ as ha_version
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .album_views import VIEW_PREFIX, AlbumViews
from .const import (
    CONF_ASSIGNED_VIEWS,
    CONF_DISPLAY_ROTATION,
    CONF_ENABLE_ANIMATIONS,
    CONF_JPEG_QUALITY,
    CONF_LAYOUT,
    CONF_MANAGE_PRO_ALBUM,
    CONF_REFRESH_INTERVAL,
    CONF_SCREEN_CYCLE_INTERVAL,
    CONF_SCREENS,
    CONF_SEND_ALL_VIEWS,
    CONF_SKIPPED_VIEWS,
    CONF_VIEW_OVERRIDES,
    CONF_WIDGETS,
    DEFAULT_DISPLAY_ROTATION,
    DEFAULT_ENABLE_ANIMATIONS,
    DEFAULT_JPEG_QUALITY,
    DEFAULT_REFRESH_INTERVAL,
    DEFAULT_SCREEN_CYCLE_INTERVAL,
    DOMAIN,
    LAYOUT_GRID_2X2,
    MAX_IMAGE_SIZE,
    REBOOT_GRACE_SECONDS,
)
from .coordinator_state import (
    DEFAULT_NOTIFICATION_SECONDS,
    ConnectionBackoff,
    FailureLogKind,
    NotificationState,
    PushDeduplicator,
    build_notification_layout,
    notification_image_widget,
)
from .coordinator_state import (
    notification_seconds as _notification_seconds,
)
from .device import DeviceState, GeekMagicDevice, RenderedDashboardRequest, SpaceInfo
from .engine import engine_available
from .frame import FrameInputs, get_forecast_cache, resolve_display_context
from .image_source import get_image_cache
from .layouts.hero import HeroLayout
from .models import brightness_from_percent, brightness_to_percent
from .radar_source import get_radar_cache
from .renderer import Renderer
from .runtime import get_store
from .typography import resolve_theme_font
from .view import (
    apply_view_overrides,
    build_layout,
    layout_widgets,
    render_animated,
    render_still,
)
from .widgets.base import Widget, WidgetConfig
from .widgets.camera import CameraWidget
from .widgets.clock import ClockWidget
from .widgets.image import ImageWidget
from .widgets.text import TextWidget

if TYPE_CHECKING:
    from PIL import Image

    from .layouts.base import Layout
    from .store import GeekMagicStore
    from .widgets.state import WidgetState

_LOGGER = logging.getLogger(__name__)

# Re-exported for callers/tests importing these from coordinator.
__all__ = [
    "CONF_ASSIGNED_VIEWS",
    "DEFAULT_NOTIFICATION_SECONDS",
    "GeekMagicCoordinator",
    "_notification_seconds",
]

# Raw brightness applied on resume when the pause state was restored after an
# HA restart, which wipes the remembered pre-pause value (issue #177). Clamped
# to the firmware maximum where it is applied. Deliberately raw rather than a
# percentage: on the Ultra this is the stock web UI's maximum, not the 255
# backlight peak, so a presence automation resuming at night isn't blinding.
DEFAULT_RESUME_BRIGHTNESS = 100

# Slack on the View Cycling deadline. When the cycle interval drives the
# updates, each update lands one interval after the previous one, and the
# view change it should make must not hinge on a few milliseconds of jitter
# between the two wall-clock readings: missing it doubles the interval.
CYCLE_DEADLINE_SLACK = 0.5  # seconds


@dataclass
class _Hold:
    """A view shown for a while (``geekmagic.show_view`` with a duration).

    View Cycling waits while it lasts; when it ends, the display goes back
    to what it showed before: a view (by id: indices move when views are
    reassigned) or a firmware built-in mode.
    """

    view_id: str
    return_view_id: str | None
    return_builtin: int | None
    cancel: CALLBACK_TYPE


class GeekMagicCoordinator(DataUpdateCoordinator):
    """Coordinator for GeekMagic display updates."""

    def __init__(
        self,
        hass: HomeAssistant,
        device: GeekMagicDevice,
        options: dict[str, Any],
        config_entry: Any = None,
    ) -> None:
        """Initialize the coordinator.

        Args:
            hass: Home Assistant instance
            device: GeekMagic device client
            options: Integration options
            config_entry: Config entry reference for entity registration
        """
        self.device = device
        self.options = self._migrate_options(options)
        self.renderer = Renderer()
        self._layouts: list = []  # List of layouts for each screen
        # The view each layout was built from (see ``screen_view_ids``)
        self._view_ids: list[str] = []
        self._current_screen: int = 0
        self._last_screen_change: float = time.monotonic()
        self._last_image: bytes | None = None  # PNG bytes for camera preview
        self._last_update_time: float | None = None
        self.config_entry = config_entry
        # Camera snapshots, album art, pictures, history, forecasts and
        # templates: gathered before each render, kept between them
        self._inputs = FrameInputs(hass)
        # True only when the last cycle rendered a PNG that differs from the
        # previous preview; the preview image entity bumps its state on it.
        self._preview_just_updated: bool = False

        # Device state (updated on refresh)
        self._device_state: DeviceState | None = None
        self._space_info: SpaceInfo | None = None
        self._device_brightness: int | None = None
        self._last_brightness_poll: float = 0.0  # Monotonic timestamp of last brightness poll
        self._brightness_poll_interval: float = 600  # 10 minutes

        # Upload dedup (issue #96): pure state machine tracking last push & epoch.
        self._push_dedup = PushDeduplicator()
        # Serializes frame pushes and device theme/mode switches so an in-flight
        # upload cannot finish after a built-in mode selection and switch the
        # device back to custom image mode (issue #344).
        self._device_mode_lock = asyncio.Lock()
        # Send All Views (Pro): the other assigned views in the device's album
        self._album = AlbumViews(hass, self)

        # Notification state
        self._notification = NotificationState()
        self._notification_clear_handle: asyncio.TimerHandle | None = None
        self._hold: _Hold | None = None

        # Display mode tracking
        # "custom" = integration renders views, "builtin" = device shows built-in mode
        self._display_mode: str = "custom"
        # Bumped whenever a view is shown on request (select entity, panel),
        # so the display select writes its state for explicit changes but
        # not for cycling (see GeekMagicDisplaySelect).
        self.view_selection_serial: int = 0
        self._builtin_theme: int = 0  # Device theme when in builtin mode
        self._custom_display_requested: bool = bool(self.options.get(CONF_ASSIGNED_VIEWS))

        # Sleep/wake state — when paused, the render/upload cycle is skipped entirely
        self._paused: bool = False
        self._pre_pause_brightness: int | None = None
        # Set when the paused state was restored after an HA restart: the
        # pre-pause brightness is unknown, so the next resume falls back to
        # DEFAULT_RESUME_BRIGHTNESS instead of leaving the screen dark.
        self._needs_resume_heal: bool = False

        # Backoff state for handling offline devices and reboot grace windows.
        self._backoff = ConnectionBackoff(
            int(options.get(CONF_REFRESH_INTERVAL, DEFAULT_REFRESH_INTERVAL))
        )

        # Get refresh interval from options
        interval = self.options.get(CONF_REFRESH_INTERVAL, DEFAULT_REFRESH_INTERVAL)

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=interval),
            request_refresh_debouncer=Debouncer(
                hass,
                _LOGGER,
                cooldown=0.2,
                immediate=True,
            ),
        )

        _LOGGER.debug(
            "Initialized GeekMagic coordinator for %s with refresh interval %ds",
            device.host,
            interval,
        )

        # Initialize screens
        self._setup_screens()
        self._apply_update_interval()

    # Forwarding properties to extracted state machines for backward compatibility.

    @property
    def _last_push(self) -> tuple[Any, float] | None:
        return self._push_dedup.last_push

    @_last_push.setter
    def _last_push(self, value: tuple[Any, float] | None) -> None:
        self._push_dedup.last_push = value

    @property
    def _push_epoch(self) -> int:
        return self._push_dedup.epoch

    @_push_epoch.setter
    def _push_epoch(self, value: int) -> None:
        self._push_dedup.epoch = value

    @property
    def _consecutive_failures(self) -> int:
        return self._backoff.consecutive_failures

    @_consecutive_failures.setter
    def _consecutive_failures(self, value: int) -> None:
        self._backoff.consecutive_failures = value

    @property
    def _device_offline(self) -> bool:
        return self._backoff.device_offline

    @_device_offline.setter
    def _device_offline(self, value: bool) -> None:
        self._backoff.device_offline = value

    @property
    def _reboot_deadline(self) -> float | None:
        return self._backoff.reboot_deadline

    @_reboot_deadline.setter
    def _reboot_deadline(self, value: float | None) -> None:
        self._backoff.reboot_deadline = value

    @property
    def _base_update_interval(self) -> int:
        return self._backoff.base_interval

    @_base_update_interval.setter
    def _base_update_interval(self, value: int) -> None:
        self._backoff.base_interval = value

    @property
    def _notification_data(self) -> dict[str, Any] | None:
        return self._notification.data

    @_notification_data.setter
    def _notification_data(self, value: dict[str, Any] | None) -> None:
        self._notification.data = value

    @property
    def _notification_expiry(self) -> float:
        return self._notification.expiry

    @_notification_expiry.setter
    def _notification_expiry(self, value: float) -> None:
        self._notification.expiry = value

    @property
    def _notification_restore_builtin_theme(self) -> int | None:
        return self._notification.restore_builtin_theme

    @_notification_restore_builtin_theme.setter
    def _notification_restore_builtin_theme(self, value: int | None) -> None:
        self._notification.restore_builtin_theme = value

    def _migrate_options(self, options: dict[str, Any]) -> dict[str, Any]:
        """Migrate old single-screen options to new multi-screen format.

        Only the screens container changes. Every option that does not
        describe the layout is carried over unchanged: brightness, screen
        cycle interval, animations, JPEG quality, display rotation and the
        assigned views are independent of the old single-screen shape, and
        dropping them reset the user's settings on every reload.

        Args:
            options: Original options dictionary

        Returns:
            Migrated options with screens structure
        """
        if CONF_SCREENS in options or options.get(CONF_ASSIGNED_VIEWS):
            return options  # Already in a current format

        # Convert old format to new format
        return {
            **options,
            CONF_REFRESH_INTERVAL: options.get(CONF_REFRESH_INTERVAL, DEFAULT_REFRESH_INTERVAL),
            CONF_SCREEN_CYCLE_INTERVAL: options.get(
                CONF_SCREEN_CYCLE_INTERVAL, DEFAULT_SCREEN_CYCLE_INTERVAL
            ),
            CONF_SCREENS: [
                {
                    "name": "Screen 1",
                    CONF_LAYOUT: options.get(CONF_LAYOUT, LAYOUT_GRID_2X2),
                    CONF_WIDGETS: options.get(CONF_WIDGETS, [{"type": "clock", "slot": 0}]),
                }
            ],
        }

    def _setup_screens(self) -> None:
        """Set up all screens with their layouts and widgets.

        Supports two config formats:
        - New format: assigned_views list referencing global views in store
        - Legacy format: screens list with inline config (for backward compatibility)
        """
        self._layouts = []
        self._view_ids = []
        # New widgets, new template sources: drop the compiled ones
        self._inputs.widget_templates.clear()
        self._album.inputs.widget_templates.clear()

        # Check for new format first (global views)
        assigned_views = self.options.get(CONF_ASSIGNED_VIEWS, [])
        if assigned_views:
            self._setup_from_global_views(assigned_views)
        else:
            # Fall back to legacy format
            self._setup_from_legacy_screens()

        # Ensure current screen is valid
        if self._current_screen >= len(self._layouts):
            _LOGGER.debug(
                "Current screen %d out of range, resetting to 0",
                self._current_screen,
            )
            self._current_screen = 0

    def _setup_from_global_views(self, view_ids: list[str]) -> None:
        """Set up layouts from global views in store.

        Args:
            view_ids: List of view IDs to load
        """
        store = self._get_store()
        if not store:
            _LOGGER.warning("Store not available, falling back to legacy config")
            self._setup_from_legacy_screens()
            return

        _LOGGER.debug("Setting up %d view(s) from global store", len(view_ids))

        view_overrides = self.options.get(CONF_VIEW_OVERRIDES, {})
        for i, view_id in enumerate(view_ids):
            view_config = store.get_view(view_id)
            if not view_config:
                _LOGGER.warning("View %s not found in store, skipping", view_id)
                continue

            view_name = view_config.get("name", f"View {i + 1}")
            effective_view = apply_view_overrides(
                view_config,
                view_overrides.get(view_id) if isinstance(view_overrides, dict) else None,
            )
            layout = build_layout(effective_view, font_settings=store.font_settings)
            self._layouts.append(layout)
            self._view_ids.append(view_id)
            _LOGGER.debug(
                "Created view %d '%s' with layout %s (%d slots)",
                i,
                view_name,
                view_config.get("layout", LAYOUT_GRID_2X2),
                layout.get_slot_count(),
            )

    @property
    def screen_view_ids(self) -> list[str]:
        """The view each layout was built from, in screen order.

        ``assigned_views`` can name a view the store no longer has. That
        view gets no layout, so the two lists differ in length and every
        index past the gap would name the wrong screen if it read the
        option instead. This list is the one ``_layouts`` indexes.
        """
        return self._view_ids

    @property
    def skipped_view_ids(self) -> list[str]:
        """Assigned views View Cycling and next/previous step over."""
        return list(self.options.get(CONF_SKIPPED_VIEWS, []))

    def _cycles(self, index: int) -> bool:
        """Whether View Cycling stops at the screen at ``index``.

        Legacy ``screens`` configs have no view ids (``_view_ids`` is
        empty while ``_layouts`` is not): every one of their screens cycles.
        """
        if index >= len(self._view_ids):
            return True
        return self._view_ids[index] not in self.options.get(CONF_SKIPPED_VIEWS, ())

    def _cycle_target(self, delta: int) -> int | None:
        """The screen after (``delta`` 1) or before (-1) the current one.

        Skipped views are stepped over. None when no other screen cycles:
        a single view, or every other one skipped. A skipped view on screen
        (shown on request) still has a target, so cycling moves off it.
        """
        count = len(self._layouts)
        for step in range(1, count):
            index = (self._current_screen + delta * step) % count
            if self._cycles(index):
                return index
        return None

    def _setup_from_legacy_screens(self) -> None:
        """Set up layouts from legacy screens config (backward compatibility)."""
        screens = self.options.get(CONF_SCREENS, [])
        store = self._get_store()
        _LOGGER.debug("Setting up %d screen(s) from legacy config", len(screens))

        for i, screen_config in enumerate(screens):
            screen_name = screen_config.get("name", f"Screen {i + 1}")
            layout = build_layout(
                screen_config, font_settings=store.font_settings if store else None
            )
            self._layouts.append(layout)
            _LOGGER.debug(
                "Created screen %d '%s' with layout %s (%d slots)",
                i,
                screen_name,
                screen_config.get(CONF_LAYOUT, LAYOUT_GRID_2X2),
                layout.get_slot_count(),
            )

    def _get_store(self) -> GeekMagicStore | None:
        """Get the global view store.

        Returns:
            Store instance or None if not available
        """
        return get_store(self.hass)

    def _create_welcome_layout(self, entity_count: int = 0) -> Layout:
        """Create a welcome layout showcasing widgets with HA info.

        ``entity_count`` is snapshotted by the caller in the event loop:
        the layouts render in an executor thread, where reading
        ``hass.states`` is not safe.

        Returns:
            A HeroLayout with clock, HA version, and entity stats.
        """
        layout = HeroLayout(footer_slots=3, hero_ratio=0.65, padding=8, gap=8)

        # Hero: Clock widget showing current time. No explicit color — the
        # widget defaults to theme.text_primary so the welcome screen reads
        # correctly under light themes too.
        clock = ClockWidget(
            WidgetConfig(
                widget_type="clock",
                slot=0,
                options={"show_date": True, "show_seconds": False},
            )
        )
        layout.set_widget(0, clock)

        # Footer: HA version, entity count, setup hint — uniform
        # text_primary values under text_secondary captions, in the
        # watchOS three-band style.
        for slot, label, text in (
            (1, "HA", ha_version),
            (2, "Entities", str(entity_count)),
            (3, "Setup", "Ready"),
        ):
            layout.set_widget(
                slot,
                TextWidget(
                    WidgetConfig(
                        widget_type="text",
                        slot=slot,
                        label=label,
                        options={"text": text, "size": "small", "align": "center"},
                    )
                ),
            )

        return layout

    def _get_entity_count(self) -> int:
        """Get total number of entities in Home Assistant (event loop only)."""
        try:
            return len(self.hass.states.async_all())
        except Exception:
            return 0

    @property
    def current_screen(self) -> int:
        """Get current screen index."""
        return self._current_screen

    @property
    def screen_count(self) -> int:
        """Get total number of screens."""
        return len(self._layouts)

    @property
    def current_screen_name(self) -> str:
        """Get current screen name."""
        # Check for new format first
        assigned_views = self.options.get(CONF_ASSIGNED_VIEWS, [])
        if assigned_views:
            # Index the list the layouts were built from: a view the store
            # lost leaves a gap in ``assigned_views`` that ``_layouts``
            # does not have (see ``screen_view_ids``).
            if 0 <= self._current_screen < len(self._view_ids):
                store = self._get_store()
                if store:
                    view = store.get_view(self._view_ids[self._current_screen])
                    if view:
                        return view.get("name", f"View {self._current_screen + 1}")
            return "Unknown"

        # Legacy format
        screens = self.options.get(CONF_SCREENS, [])
        if 0 <= self._current_screen < len(screens):
            return screens[self._current_screen].get("name", f"Screen {self._current_screen + 1}")
        return "Unknown"

    async def async_set_screen(self, screen_index: int) -> None:
        """Switch to a specific screen.

        Args:
            screen_index: Screen index (0-based)
        """
        if 0 <= screen_index < len(self._layouts):
            self.cancel_hold()
            self._notification_restore_builtin_theme = None
            self._current_screen = screen_index
            self._last_screen_change = time.monotonic()
            self._custom_display_requested = True

            # If in builtin mode, switch to custom mode so the screen change is rendered
            if self._display_mode == "builtin":
                _LOGGER.debug("Switching from builtin to custom mode for screen change")
                await self._async_leave_builtin_mode()

            # A requested screen change is an explicit choice, not cycling:
            # the Display select names the view now on screen, the same way
            # it does for a view shown from the panel. View Cycling keeps
            # changing screens without this bump, so the recorder stays quiet.
            self.view_selection_serial += 1
            # Out-of-cycle: nothing has rendered yet, so the preview the
            # entities last saw is not this one (as in
            # ``async_notify_options_changed``).
            self._preview_just_updated = False
            self.async_update_listeners()

            await self.async_request_refresh()

    async def _async_leave_builtin_mode(self) -> None:
        """Hand the screen back from a firmware built-in mode to HA renders.

        The device keeps showing its built-in theme until told to show the
        custom image again, so the theme switch goes first: if it fails,
        the coordinator stays in builtin mode rather than believing it
        renders to a screen nobody sees.
        """
        async with self._device_mode_lock:
            await self.device.set_theme_custom()
            self._display_mode = "custom"
            # The built-in theme replaced the frame on screen behind our back:
            # re-upload even if the next render matches the last push.
            self._invalidate_push()
            # Keeps the device-state sync from flipping straight back to
            # builtin while the device still reports its built-in theme.
            self._custom_display_requested = True

    async def async_set_builtin_mode(self, theme: int) -> None:
        """Switch the device to a firmware built-in mode.

        Serialized with frame uploads so an in-flight upload cannot finish
        after the theme change and switch the device back to custom image
        mode (issue #344).
        """
        async with self._device_mode_lock:
            await self.device.set_theme(theme)
            self.set_display_mode("builtin", theme)

    @property
    def device_cycle_interval(self) -> int:
        """Seconds per view while the device cycles by itself (Send All Views), else 0.

        Then nothing here knows which view is on screen.
        """
        return self._album.cycle_interval

    @property
    def view_on_screen(self) -> str | None:
        """Id of the view known to be on screen; None while the device cycles."""
        return None if self.device_cycle_interval else self.current_view_id

    @property
    def current_view_id(self) -> str | None:
        """Id of the assigned view on screen, or None in a built-in mode."""
        if self._display_mode != "custom":
            return None
        if 0 <= self._current_screen < len(self._view_ids):
            return self._view_ids[self._current_screen]
        return None

    async def async_show_view_index(self, index: int) -> None:
        """Show the assigned view at ``index`` now (leaves any built-in mode).

        The one path for an explicit choice of view, shared by the display
        select and the panel.
        """
        self.set_display_mode("custom", index)
        self.view_selection_serial += 1
        # Entities (the display select) reflect the choice now, not after
        # the debounced refresh renders it. The preview has not changed
        # yet either, so clear the last render's flag first.
        self._preview_just_updated = False
        self.async_update_listeners()
        await self.async_refresh_display()

    async def async_show_view(self, view_id: str) -> None:
        """Show an assigned view by id (names are ambiguous, ids are not)."""
        if view_id not in self.options.get(CONF_ASSIGNED_VIEWS, []):
            raise ValueError(f"View {view_id} is not assigned to this display")
        if view_id not in self._view_ids:
            raise ValueError(f"View {view_id} has no screen: the view store no longer has it")
        await self.async_show_view_index(self._view_ids.index(view_id))

    async def async_show_view_for(self, view_id: str, seconds: float | None) -> None:
        """Show an assigned view now; with ``seconds``, go back afterwards.

        For ``seconds`` View Cycling waits, then the display returns to
        what it showed before: the previous view, or the built-in mode it
        was in. A show that replaces a running one keeps the first one's
        way back. Any other choice of what to show ends the hold early.
        """
        if self._hold is not None:
            return_view, return_builtin = self._hold.return_view_id, self._hold.return_builtin
        elif self._display_mode == "builtin":
            return_view, return_builtin = None, self._builtin_theme
        else:
            return_view, return_builtin = self.current_view_id, None
        await self.async_show_view(view_id)
        if seconds:
            cancel = async_call_later(self.hass, seconds, self._end_hold)
            self._hold = _Hold(view_id, return_view, return_builtin, cancel)

    @property
    def held_view_id(self) -> str | None:
        """The view a timed ``show_view`` holds on screen, if any."""
        return self._hold.view_id if self._hold else None

    def cancel_hold(self) -> None:
        """Forget a timed ``show_view``: no return, cycling resumes."""
        if self._hold is not None:
            self._hold.cancel()
            self._hold = None

    async def async_shutdown(self) -> None:
        """Stop the cycle and cancel what is scheduled for later.

        ``DataUpdateCoordinator`` cancels its own refresh; the timed
        ``show_view`` and the notification clear are ours, and one firing
        after the entry unloaded would render against a coordinator HA no
        longer has.
        """
        self.cancel_hold()
        self._album.cancel()
        if self._notification_clear_handle is not None:
            self._notification_clear_handle.cancel()
            self._notification_clear_handle = None
        await super().async_shutdown()

    @callback
    def _end_hold(self, _now: datetime) -> None:
        """The hold's time is up: go back to what was on screen before."""
        hold, self._hold = self._hold, None
        if hold is not None:
            self.hass.async_create_task(self._async_return_from_hold(hold))

    async def _async_return_from_hold(self, hold: _Hold) -> None:
        if self.current_view_id != hold.view_id:
            return
        if hold.return_builtin is not None:
            try:
                await self.async_set_builtin_mode(hold.return_builtin)
            except Exception as err:
                _LOGGER.warning(
                    "Failed to restore built-in theme %d after show_view: %s",
                    hold.return_builtin,
                    err,
                )
                return
            self.view_selection_serial += 1
            self._preview_just_updated = False
            self.async_update_listeners()
            await self.async_request_refresh()
        elif hold.return_view_id in self._view_ids and hold.return_view_id != hold.view_id:
            try:
                await self.async_show_view_index(self._view_ids.index(hold.return_view_id))
            except Exception as err:
                # The view is chosen; the next update that reaches the
                # device shows it.
                _LOGGER.warning("Failed to show the view again after show_view: %s", err)
        else:
            # Nothing to go back to: View Cycling takes over from here, with
            # a full interval on the view that was held.
            self._last_screen_change = time.monotonic()
            if self._album.enabled:
                await self._album.async_resume_slideshow()

    async def async_next_screen(self) -> None:
        """Switch to the next view View Cycling would show (skipped ones are stepped over)."""
        await self._async_step_screen(1)

    async def async_previous_screen(self) -> None:
        """Switch to the previous view View Cycling would show."""
        await self._async_step_screen(-1)

    async def _async_step_screen(self, delta: int) -> None:
        if not self._layouts:
            return
        target = self._cycle_target(delta)
        # Nowhere to step: show the current view again (that still leaves
        # a built-in mode, as a single-view rotation always did).
        await self.async_set_screen(self._current_screen if target is None else target)

    @callback
    def async_notify_options_changed(self) -> None:
        """Let entities show changed options now, not after the next render.

        Option-backed entities (View Cycling, the cycle interval, ...) read
        ``self.options``; without this they only write state once the
        debounced refresh has rendered and uploaded a frame, which takes
        seconds for an animated view and up to the 10 s refresh cooldown for
        a second change. The preview has not changed, so clear the flag left
        over from the last render first.
        """
        self._preview_just_updated = False
        self.async_update_listeners()

    def update_options(self, options: dict[str, Any]) -> None:
        """Update coordinator options.

        Args:
            options: New options dictionary
        """
        migrated = self._migrate_options(options)
        changed = {
            key
            for key in migrated.keys() | self.options.keys()
            if migrated.get(key) != self.options.get(key)
        }
        self._album.options_changed(changed, bool(migrated.get(CONF_SEND_ALL_VIEWS)))
        if changed == {CONF_SKIPPED_VIEWS}:
            # Which views cycle changes no screen and no frame: no rebuild,
            # no cache flush, no forced upload (a flash write) for an
            # automation that flips it often.
            self.options = migrated
            self._apply_update_interval()
            return

        old_assigned_views = list(self.options.get(CONF_ASSIGNED_VIEWS, []))
        # The view on screen, by id: indices into ``assigned_views`` and
        # into the layouts are not the same list (see ``screen_view_ids``).
        shown = (
            self._view_ids[self._current_screen]
            if 0 <= self._current_screen < len(self._view_ids)
            else None
        )
        self.options = migrated
        new_assigned_views = list(self.options.get(CONF_ASSIGNED_VIEWS, []))

        if new_assigned_views and new_assigned_views != old_assigned_views:
            _LOGGER.debug("Assigned views changed; switching device to custom render mode")
            self._notification_restore_builtin_theme = None
            self._display_mode = "custom"
            self._custom_display_requested = True
            if shown not in new_assigned_views:
                self._current_screen = min(self._current_screen, len(new_assigned_views) - 1)
                self._last_screen_change = time.monotonic()

        # Rebuild all screens, then derive the update interval from them
        self._setup_screens()
        # Keep looking at the same view wherever the rebuilt list now puts
        # it: a view the store lost leaves a gap in ``assigned_views`` that
        # the layouts do not have, so its index there is not the screen.
        if shown is not None and shown in self._view_ids:
            self._current_screen = self._view_ids.index(shown)
        if self._hold is not None and self._hold.view_id not in self._view_ids:
            self.cancel_hold()
        self._apply_update_interval()

        # Config changed: fetch forecasts and pictures afresh on the next render
        get_forecast_cache(self.hass).invalidate()
        get_image_cache(self.hass).invalidate()
        self._invalidate_push()

    def _tick_interval(self) -> int:
        """Return the seconds between two updates.

        View Cycling is evaluated on each update, so it can never change
        views faster than updates run. A cycle interval shorter than the
        refresh interval therefore sets the update pace itself (issue
        #218); a longer one changes views on the first update after it
        has elapsed.
        """
        refresh = int(self.options.get(CONF_REFRESH_INTERVAL, DEFAULT_REFRESH_INTERVAL))
        cycle = int(self.options.get(CONF_SCREEN_CYCLE_INTERVAL, DEFAULT_SCREEN_CYCLE_INTERVAL))
        if 0 < cycle < refresh and self._has_cycle() and not self._album.enabled:
            return cycle
        return refresh

    def _has_cycle(self) -> bool:
        """Whether View Cycling has more than one screen to move between.

        Independent of the screen showing, so the update pace does not
        change with every step: a single cycled view among skipped ones
        still counts (cycling moves off a skipped view shown on request).
        """
        return len(self._layouts) > 1 and any(self._cycles(i) for i in range(len(self._layouts)))

    def _apply_update_interval(self) -> None:
        """Set the update interval (and the backoff base) from the options."""
        self._base_update_interval = self._tick_interval()
        self.update_interval = timedelta(seconds=self._base_update_interval)

    def _build_widget_states(self, layout: Layout) -> dict[int, WidgetState]:
        """Build each widget's state from the gathered inputs (executor)."""
        return self._inputs.widget_states(layout)

    async def _async_gather_inputs(self, screen: int) -> None:
        """Gather everything a frame of ``screen`` reads, templates last."""
        self._inputs.display = resolve_display_context(self.hass, self.config_entry)
        await self._inputs.async_gather(self._frame_widgets(screen))

    def _frame_widgets(self, screen: int) -> list[Widget]:
        """The widgets a frame of ``screen`` can draw.

        The screen's own widgets, plus an active notification's picture:
        ``_render_display`` decides in the executor whether the
        notification still shows, so its inputs are gathered too.
        """
        widgets = layout_widgets(self._layouts[screen]) if 0 <= screen < len(self._layouts) else []
        if self._notification_data:
            notify_widget = self._notification_image_widget(self._notification_data)
            if notify_widget is not None:
                widgets.append(notify_widget)
        return widgets

    def _render_display(
        self, screen: int | None = None, entity_count: int = 0
    ) -> tuple[bytes, bytes, str]:
        """Render the display image (runs in executor thread).

        Args:
            screen: Screen index to render, pinned by the caller in the
                event loop (defaults to the current screen).
            entity_count: Entity total for the welcome layout, pinned by
                the caller in the event loop too — ``hass.states`` is not
                readable from this thread.

        Returns:
            Tuple of (payload_bytes, png_preview, filename). The payload
            is a JPEG for still screens, or an animated GIF when the
            Animations switch is on and the current view contains
            animated widgets.
        """
        # Resolve the layout to render (current screen, notification
        # override, or the welcome screen).
        if screen is None:
            screen = self._current_screen
        if self._layouts and 0 <= screen < len(self._layouts):
            layout = self._layouts[screen]
            if (
                self._notification.is_active(time.monotonic())
                and self._notification.data is not None
            ):
                _LOGGER.debug("Rendering active notification")
                layout = self._create_notification_layout(self._notification.data)
        else:
            _LOGGER.debug("No screens configured, rendering welcome screen")
            layout = self._create_welcome_layout(entity_count)

        _LOGGER.debug(
            "Rendering layout %s with %d widgets",
            type(layout).__name__,
            sum(1 for s in layout.slots if s.widget is not None),
        )
        payload, frame, filename = self._encode(layout, self._build_widget_states(layout))
        rotation = self.options.get(CONF_DISPLAY_ROTATION, DEFAULT_DISPLAY_ROTATION)
        return payload, self.renderer.to_png(frame, rotation=rotation), filename

    def render_album_view(
        self, layout: Layout, inputs: FrameInputs, stem: str
    ) -> tuple[bytes, bytes, str]:
        """Render a view for the album (executor): payload, PNG, filename."""
        payload, frame, filename = self._encode(layout, inputs.widget_states(layout), stem)
        rotation = self.options.get(CONF_DISPLAY_ROTATION, DEFAULT_DISPLAY_ROTATION)
        return payload, self.renderer.to_png(frame, rotation=rotation), filename

    def _encode(
        self, layout: Layout, widget_states: dict[int, WidgetState], stem: str = "dashboard"
    ) -> tuple[bytes, Image.Image, str]:
        """Render ``layout`` to what the device is sent: payload, frame, filename."""
        rotation = self.options.get(CONF_DISPLAY_ROTATION, DEFAULT_DISPLAY_ROTATION)
        jpeg_quality = self.options.get(CONF_JPEG_QUALITY, DEFAULT_JPEG_QUALITY)

        # Animated path (opt-in): render CSS animations to a looping GIF.
        if (
            self.options.get(CONF_ENABLE_ANIMATIONS, DEFAULT_ENABLE_ANIMATIONS)
            and engine_available()
            and layout.has_animated_widgets()
        ):
            animation = render_animated(self.renderer, layout, widget_states, rotation)
            if animation is not None:
                if animation.fits_upload:
                    return animation.gif, animation.first_frame, f"{stem}.gif"
                # Ship the first frame as a still instead of an upload the
                # device would reject.
                _LOGGER.warning(
                    "Animated GIF is %d bytes (budget %d); uploading a still frame instead",
                    len(animation.gif),
                    MAX_IMAGE_SIZE,
                )
                jpeg_data = self.renderer.to_jpeg(
                    animation.first_frame, quality=jpeg_quality, rotation=rotation
                )
                return jpeg_data, animation.first_frame, f"{stem}.jpg"
            _LOGGER.warning("Animated render failed; falling back to a still frame")

        img = render_still(self.renderer, layout, widget_states)
        jpeg_data = self.renderer.to_jpeg(img, quality=jpeg_quality, rotation=rotation)
        return jpeg_data, img, f"{stem}.jpg"

    async def trigger_notification(self, data: dict[str, Any]) -> None:
        """Trigger a notification on this device.

        Args:
            data: Notification data (message, title, icon, duration, etc.)
        """
        # A firmware built-in owns the screen, and the update cycle skips
        # rendering while it does: without handing the screen back first, the
        # refresh below drew nothing and the notification expired unseen.
        # Remember the theme so _clear_notification can restore it afterwards.
        restore_theme: int | None = None
        if self._display_mode == "builtin":
            restore_theme = self._builtin_theme
            await self._async_leave_builtin_mode()

        duration = self._notification.activate(
            data, time.monotonic(), restore_builtin_theme=restore_theme
        )
        self._invalidate_push()

        # A notification picture is often a fresh snapshot behind a fixed
        # URL: fetch it now rather than show a cached earlier one.
        notify_widget = self._notification_image_widget(data)
        if isinstance(notify_widget, ImageWidget) and notify_widget.source:
            get_image_cache(self.hass).invalidate(notify_widget.source)
        elif isinstance(notify_widget, CameraWidget) and notify_widget.config.entity_id:
            # An image entity is read afresh too (camera snapshots always are)
            get_image_cache(self.hass).invalidate_entity(notify_widget.config.entity_id)

        # Cancel any pending clear callback to prevent race conditions
        if self._notification_clear_handle is not None:
            self._notification_clear_handle.cancel()

        # Schedule cleanup and store handle for potential cancellation
        self._notification_clear_handle = self.hass.loop.call_later(
            duration, self._clear_notification
        )

        # Force immediate refresh
        await self.async_request_refresh()

    def _clear_notification(self) -> None:
        """Clear the active notification and refresh."""
        self._notification_clear_handle = None
        restore_theme = self._notification.clear()
        self._invalidate_push()
        # Use fire-and-forget for the refresh since this is a callback
        self.hass.async_create_task(self._async_finish_notification(restore_theme))

    async def _async_finish_notification(self, restore_theme: int | None) -> None:
        """Restore an interrupted built-in theme (if any), then refresh."""
        if restore_theme is not None:
            try:
                await self.async_set_builtin_mode(restore_theme)
                self._preview_just_updated = False
                self.async_update_listeners()
            except Exception as err:
                _LOGGER.warning(
                    "Failed to restore built-in theme %d after notification: %s",
                    restore_theme,
                    err,
                )
        await self.async_request_refresh()

    def _create_notification_layout(self, data: dict[str, Any] | None) -> Layout:
        """Create a layout for a notification.

        Args:
            data: Notification data

        Returns:
            Layout: HeroSimpleLayout (with message) or FullscreenLayout (image only)
        """
        layout = build_notification_layout(data)
        if store := self._get_store():
            layout.theme = resolve_theme_font(layout.theme, store.font_settings)
        return layout

    @staticmethod
    def _notification_image_widget(data: dict[str, Any]) -> CameraWidget | ImageWidget | None:
        """The hero widget for a notification's picture, if it has one."""
        return notification_image_widget(data)

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data and update display.

        Implements exponential backoff when device is offline to reduce
        log spam and resource usage. When the device comes back online,
        the update interval is restored to normal.

        Returns:
            Dictionary with update status
        """
        # Listeners read this flag after every cycle; only a cycle that
        # renders new content raises it again below.
        self._preview_just_updated = False
        try:
            if self._paused:
                return {"success": True, "paused": True}

            # If device was offline, do a lightweight connectivity check first
            # to avoid expensive rendering operations
            if self._device_offline:
                try:
                    result = await self.device.test_connection()
                except Exception as conn_err:
                    if self._reboot_in_progress():
                        return self._rebooting_status(conn_err)
                    # test_connection itself failed - treat as still offline
                    self._backoff.record_failure()
                    self._apply_backoff()
                    self._log_offline_status(str(conn_err))
                    raise UpdateFailed(f"Device offline: {conn_err}") from conn_err

                if not result.success:
                    if self._reboot_in_progress():
                        return self._rebooting_status(result.message)
                    # Still offline - update backoff and raise
                    self._backoff.record_failure()
                    self._apply_backoff()
                    error_msg = result.message or "Connection failed"
                    self._log_offline_status(error_msg)
                    raise UpdateFailed(f"Device offline: {error_msg}")  # noqa: TRY301

                # Device is back online! (A reboot logs its own return
                # once the dashboard is pushed again.)
                _LOGGER.log(
                    logging.DEBUG if self._reboot_deadline is not None else logging.INFO,
                    "GeekMagic device %s is back online after %d failed attempts",
                    self.device.host,
                    self._consecutive_failures,
                )
                self._reset_backoff()
                # Whatever it shows after the outage, it is not ours to trust
                self._invalidate_push()

            _LOGGER.debug(
                "Starting display update for screen %d/%d (%s)",
                self._current_screen + 1,
                len(self._layouts),
                self.current_screen_name,
            )

            # Check for auto-cycling
            cycle_interval = self.options.get(
                CONF_SCREEN_CYCLE_INTERVAL, DEFAULT_SCREEN_CYCLE_INTERVAL
            )
            # A timed show_view holds its view: cycling waits for its end
            target = self._cycle_target(1) if self._hold is None else None
            if (
                target is None
                and self._display_mode == "builtin"
                and self._cycles(self._current_screen)
            ):
                # A built-in is one stop of the rotation: with no other view
                # cycling, it hands back to the one that does.
                target = self._current_screen
            if self._album.enabled and self._display_mode == "custom":
                # The device cycles through its album; only advance off the
                # current screen if it was skipped while cycling (not held or
                # picked), so a skipped view never stays stuck in dashboard.jpg.
                if (
                    cycle_interval > 0
                    and target is not None
                    and not self._cycles(self._current_screen)
                    and not self._album.is_holding()
                ):
                    self._current_screen = target
                    self._last_screen_change = time.monotonic()
                target = None  # The device cycles, through its album
            if cycle_interval > 0 and target is not None:
                now = time.monotonic()
                if now - self._last_screen_change >= cycle_interval - CYCLE_DEADLINE_SLACK:
                    if self._display_mode == "builtin":
                        # A built-in mode is one stop of the rotation, not
                        # its end: View Cycling reads On, so once the
                        # built-in has had its interval the rotation moves
                        # on to the next view (issue #126).
                        _LOGGER.debug(
                            "Auto-cycling out of built-in mode (theme=%d)",
                            self._builtin_theme,
                        )
                        await self._async_leave_builtin_mode()
                    old_screen = self._current_screen
                    self._current_screen = target
                    self._last_screen_change = now
                    _LOGGER.debug(
                        "Auto-cycled screen from %d to %d",
                        old_screen,
                        self._current_screen,
                    )

            # Poll device brightness on first update and every 10 minutes
            now = time.monotonic()
            if (
                self._device_brightness is None
                or now - self._last_brightness_poll >= self._brightness_poll_interval
            ):
                try:
                    self._device_brightness = await self.device.get_brightness()
                    self._last_brightness_poll = now
                    _LOGGER.debug("Polled device brightness: %d", self._device_brightness)
                except Exception as e:
                    _LOGGER.debug("Failed to poll device brightness: %s", e)

            # Fetch device state and storage info. A state read that succeeds
            # THIS cycle is also what proves the device is still reachable
            # when an unchanged frame is not re-uploaded.
            state_read = False
            try:
                self._device_state = await self.device.get_state()
                state_read = True
                self._space_info = await self.device.get_space()

                # Sync display mode with device state on first poll
                # If device is in a built-in theme, respect that
                if self._device_state and self._device_state.theme is not None:
                    device_theme = self._device_state.theme
                    if (
                        self.device.is_builtin_theme(device_theme)
                        and self._display_mode == "custom"
                        and not self._custom_display_requested
                    ):
                        # Device is in built-in mode but we thought we were in custom
                        # This can happen on startup - sync to device state
                        _LOGGER.debug(
                            "Syncing display mode from device: builtin (theme=%d)",
                            device_theme,
                        )
                        self._display_mode = "builtin"
                        self._builtin_theme = device_theme
                        self._invalidate_push()
            except Exception as e:
                _LOGGER.debug("Failed to fetch device state: %s", e)

            # Skip rendering when in built-in mode
            # The device handles display in built-in modes (Clock, Weather, System Info)
            if self._display_mode == "builtin":
                _LOGGER.debug(
                    "Skipping render - device in built-in mode (theme=%d)",
                    self._builtin_theme,
                )
                self._end_reboot_window()
                return {
                    "success": True,
                    "builtin_mode": True,
                    "theme": self._builtin_theme,
                }

            return await self._async_render_and_push(state_read)

        except UpdateFailed:
            # Re-raise UpdateFailed without additional logging (already logged)
            self.last_update_success = False
            self._invalidate_push()
            raise
        except Exception as err:
            if self._reboot_in_progress():
                # Reached the device just before it went down, or just
                # after it came back but before it was ready: probe again.
                self._device_offline = True
                return self._rebooting_status(err)
            self.last_update_success = False
            self._invalidate_push()
            self._backoff.record_failure()
            self._apply_backoff()
            self._log_connection_error(err)
            raise UpdateFailed(f"Error updating display: {err}") from err

    def _inactive_cycle_result(self) -> dict[str, Any] | None:
        """Return an early-exit cycle status if custom rendering was superseded."""
        if self._paused:
            return {"success": True, "paused": True}
        if self._display_mode == "builtin":
            return {
                "success": True,
                "builtin_mode": True,
                "theme": self._builtin_theme,
            }
        return None

    async def _async_render_and_push(self, state_read: bool) -> dict[str, Any]:
        """Gather inputs, render the pinned screen, and push unless superseded.

        If a user switches screens while a render or upload is already in
        flight, Home Assistant's Debouncer drops the follow-up request because
        its execution lock is held ("Any call is good, so abort"). Looping
        while ``view_selection_serial`` advances catches that press immediately
        — skipping the superseded upload if it hasn't started yet, or rendering
        the newly chosen screen right after the upload finishes.
        """
        for _ in range(10):
            result = await self._async_render_and_push_once(state_read)
            if result is not None:
                return result

        return {
            "success": True,
            "uploaded": False,
            "current_screen": self._current_screen,
            "screen_name": self.current_screen_name,
        }

    async def _async_render_and_push_once(self, state_read: bool) -> dict[str, Any] | None:
        """Run one render-and-push pass; return ``None`` if superseded by a screen switch."""
        # Pin the screen, push epoch, and selection serial in the loop:
        # inputs are gathered (templates last, with no await after them)
        # and the executor renders exactly that screen.
        render_screen = self._current_screen
        render_epoch = self._push_epoch
        render_selection = self.view_selection_serial
        # The welcome layout's entity count too: it is the one input the
        # executor render reads from HA itself.
        entity_count = self._get_entity_count()
        await self._async_gather_inputs(render_screen)

        if (inactive := self._inactive_cycle_result()) is not None or (
            self.view_selection_serial != render_selection
        ):
            return inactive

        # Render image in executor to avoid blocking the event loop
        # (Pillow image operations are CPU-intensive)
        payload, png_data, filename = await self.hass.async_add_executor_job(
            self._render_display, render_screen, entity_count
        )

        _LOGGER.debug(
            "Rendered %s: %d bytes (PNG preview %d bytes)",
            filename,
            len(payload),
            len(png_data),
        )

        if (inactive := self._inactive_cycle_result()) is not None or (
            self.view_selection_serial != render_selection
        ):
            return inactive

        uploaded = await self._async_push_frame(
            payload, filename, state_read, expected_epoch=render_epoch
        )

        # If a mode switch, pause, or invalidation aborted the push before
        # it ran, do not overwrite the preview with a frame the device never
        # took.
        if not uploaded:
            if (inactive := self._inactive_cycle_result()) is not None or (
                self.view_selection_serial != render_selection
            ):
                return inactive
            if render_epoch != self._push_epoch:
                return {
                    "success": True,
                    "uploaded": False,
                    "stale": True,
                    "current_screen": self._current_screen,
                    "screen_name": self.current_screen_name,
                }

        # The preview mirrors what the device shows, so it only takes a
        # render the device accepted, and only signals when the pixels
        # changed: renders are deterministic, so an unchanged screen
        # yields identical PNG bytes and causes no entity churn.
        # With Send All Views on, the preview shows every view instead.
        if not self._album.enabled and png_data != self._last_image:
            self._last_image = png_data
            self._preview_just_updated = True
        if (overview := await self._album.async_update(png_data)) is not None:
            self._last_image = overview
            self._preview_just_updated = True

        # Track success status
        self.last_update_success = True
        self._last_update_time = time.time()
        if uploaded:
            # Only a push proves the dashboard is back on screen.
            self._end_reboot_window()

        # A screen change landed while the upload was in flight: loop right
        # away for the latest screen instead of waiting for the next tick.
        if self.view_selection_serial != render_selection:
            return self._inactive_cycle_result()

        _LOGGER.debug(
            "Display update completed: screen=%s, size=%.1fKB",
            self.current_screen_name,
            len(payload) / 1024,
        )

        return {
            "success": True,
            "uploaded": uploaded,
            "size_kb": len(payload) / 1024,
            "current_screen": self._current_screen,
            "screen_name": self.current_screen_name,
        }

    def _invalidate_push(self) -> None:
        """Make the next cycle push its frame even if it is unchanged."""
        self._push_dedup.invalidate()

    async def _async_push_frame(
        self,
        payload: bytes,
        filename: str,
        state_read: bool,
        *,
        expected_epoch: int | None = None,
    ) -> bool:
        """Upload and display a frame unless the device already shows it.

        Every upload is a flash write on the device (issue #96), and renders
        are deterministic, so a frame byte-identical to the last successful
        push is skipped when all of these hold:

        - the push key matches: the payload bytes themselves (rotation and
          quality are baked into them), filename (JPEG vs GIF), Pro album
          management and the firmware profile, which decides where the
          frame is written and how it is selected;
        - that push is younger than FORCED_REPUSH_INTERVAL;
        - the device answered a state read this cycle (``state_read``), so
          a device that went offline is still caught by the push failing;
        - that state does not report a non-custom theme (a built-in mode
          picked on the device itself gets our frame back right away).

        Serialized with device theme switches via ``_device_mode_lock`` so a
        concurrent built-in mode selection cannot be clobbered when this push
        finishes, and a frame rendered before a mode switch or invalidation
        is dropped instead of uploaded (issue #344).

        Returns whether the frame was pushed. The record is cleared before
        the upload and set only after it succeeds, unless something
        invalidated it meanwhile.
        """
        async with self._device_mode_lock:
            if self._display_mode != "custom" or self._paused:
                _LOGGER.debug(
                    "Skipping frame push - display mode is %s (paused=%s)",
                    self._display_mode,
                    self._paused,
                )
                return False
            if self._push_dedup.is_stale(expected_epoch):
                _LOGGER.debug("Skipping stale frame push - push epoch changed during render")
                return False

            manage_album = bool(self.options.get(CONF_MANAGE_PRO_ALBUM, False))
            # The bytes themselves, not a digest: comparing a few dozen KB is
            # free, and hashlib.blake2b killed Home Assistant on some VMs
            # (issue #262). CPython 3.14's BLAKE2 picks its AVX2 code from
            # the CPUID bits alone, without asking whether the OS enabled AVX
            # (OSXSAVE/XGETBV); a hypervisor that advertises AVX2 but hides
            # XSAVE gets SIGILL on the first frame. Don't hash here.
            key = (
                payload,
                filename,
                manage_album,
                str(self.device.model),
            )
            if self._push_dedup.should_skip(
                key,
                state_read_ok=state_read,
                now=time.monotonic(),
                epoch=expected_epoch,
                in_builtin_theme=self._device_in_builtin_theme(),
            ):
                _LOGGER.debug("Frame unchanged and still displayed; skipping upload")
                return False

            epoch = self._push_dedup.begin_push()
            await self.device.display_rendered_dashboard(
                RenderedDashboardRequest(
                    image_data=payload,
                    filename=filename,
                    allow_destructive_album_management=manage_album,
                    try_menu_navigation=False,
                    keep_prefix=VIEW_PREFIX if self._album.enabled else None,
                )
            )
            self._album.dashboard_pushed(filename)
            self._push_dedup.record_push(key, time.monotonic(), epoch)
            return True

    def _device_in_builtin_theme(self) -> bool:
        """Return True when this cycle's device state reports a non-custom theme.

        The reported image is deliberately not compared with ours: the Pro
        shows uploads through its album without ever selecting them, and
        some firmware refuses ``/set?img=``, so that path need not name our
        file even while our frame is on screen. Firmware that reports no
        theme gives no evidence either way; only the forced re-push
        interval protects it.
        """
        state = self._device_state
        return (
            state is not None
            and state.theme is not None
            and not self.device.is_custom_theme(state.theme)
        )

    async def async_reboot(self) -> None:
        """Reboot the device and ride out the outage it causes.

        The next cycles only probe the device (no render into a device that
        is restarting), without backing off or warning, until it answers
        and takes a full push again, which restores the dashboard. A device
        still gone after ``REBOOT_GRACE_SECONDS`` is handled as offline.
        """
        # Open the window first: a cycle running during the request may
        # already hit the restarting device.
        self._backoff.start_reboot(time.monotonic(), REBOOT_GRACE_SECONDS)
        try:
            await self.device.reboot()
        except Exception as err:
            self._backoff.cancel_reboot()
            raise HomeAssistantError(
                f"Could not reboot GeekMagic device {self.device.host}: {err}"
            ) from err

        _LOGGER.info("Rebooting GeekMagic device %s", self.device.host)
        # The device took the request, so backoff from earlier failures is
        # stale. The refresh already scheduled still fires on its old
        # timer; the base interval applies from the one after it.
        self._reset_backoff()
        self._device_offline = True
        # The device reboots into whatever its firmware shows first, so an
        # unchanged frame must still be uploaded once it is back.
        self._invalidate_push()
        # Firmware may boot into a built-in mode. While rendering, that
        # must not read as the user switching to it on the device.
        if self._display_mode == "custom":
            self._custom_display_requested = True

    def _reboot_in_progress(self) -> bool:
        """Return whether a failure belongs to the outage of a requested reboot."""
        had_deadline = self._backoff.reboot_deadline is not None
        if self._backoff.is_rebooting(time.monotonic()):
            return True
        if had_deadline:
            _LOGGER.debug(
                "GeekMagic device %s did not return within the reboot window", self.device.host
            )
        return False

    def _end_reboot_window(self) -> None:
        """Close the reboot window once a full cycle reached the device."""
        if self._backoff.end_reboot():
            _LOGGER.info("GeekMagic device %s is back after reboot", self.device.host)

    def _rebooting_status(self, reason: object) -> dict[str, Any]:
        """Log a failure expected while the device reboots and report it."""
        _LOGGER.debug("GeekMagic device %s still rebooting: %s", self.device.host, reason)
        # Like any failed cycle: what the device shows next is not ours.
        self._invalidate_push()
        return {"success": False, "rebooting": True}

    def _apply_backoff(self) -> None:
        """Apply exponential backoff to update interval.

        Increases the update interval based on consecutive failures,
        capped at MAX_BACKOFF_MULTIPLIER times the base interval.
        """
        multiplier = self._backoff.multiplier()
        new_interval = self._backoff.current_interval()
        self.update_interval = timedelta(seconds=new_interval)
        _LOGGER.debug(
            "Applied backoff: interval=%ds (multiplier=%dx, failures=%d)",
            new_interval,
            multiplier,
            self._backoff.consecutive_failures,
        )

    def _reset_backoff(self) -> None:
        """Reset backoff state after successful connection."""
        self.update_interval = timedelta(seconds=self._backoff.reset())

    def _log_failure(self, detail: object, *, offline: bool) -> None:
        """Log an offline probe or connection failure with unified rate-limiting."""
        interval = (
            int(self.update_interval.total_seconds())
            if self.update_interval
            else self._backoff.base_interval
        )
        decision = self._backoff.log_decision(current_interval=interval)
        if decision.kind is FailureLogKind.FIRST:
            if offline:
                _LOGGER.warning(
                    "GeekMagic device %s is offline: %s. Will retry with exponential backoff.",
                    self.device.host,
                    detail,
                )
            else:
                _LOGGER.warning(
                    "GeekMagic device %s connection failed: %s. "
                    "Will retry with exponential backoff.",
                    self.device.host,
                    detail,
                )
        elif decision.kind is FailureLogKind.PERIODIC:
            if offline:
                _LOGGER.warning(
                    "GeekMagic device %s still offline after %d attempts (retry interval: %ds)",
                    self.device.host,
                    decision.attempts,
                    decision.retry_interval,
                )
            else:
                _LOGGER.warning(
                    "GeekMagic device %s still failing after %d attempts: %s (retry interval: %ds)",
                    self.device.host,
                    decision.attempts,
                    detail,
                    decision.retry_interval,
                )
        elif offline:
            _LOGGER.debug(
                "GeekMagic device %s offline (attempt %d): %s",
                self.device.host,
                decision.attempts,
                detail,
            )
        else:
            _LOGGER.debug(
                "GeekMagic update failed (attempt %d): %s",
                decision.attempts,
                detail,
            )

    def _log_offline_status(self, message: str) -> None:
        """Log device offline status with smart verbosity."""
        self._log_failure(message, offline=True)

    def _log_connection_error(self, err: Exception) -> None:
        """Log connection error with smart verbosity."""
        self._log_failure(err, offline=False)

    @property
    def last_image(self) -> bytes | None:
        """Get the last rendered image as PNG bytes."""
        return self._last_image

    @property
    def preview_just_updated(self) -> bool:
        """Check if the last refresh cycle rendered a new preview image."""
        return self._preview_just_updated

    @property
    def device_name(self) -> str:
        """Get device display name."""
        if self.config_entry and self.config_entry.title:
            return self.config_entry.title
        return f"GeekMagic {self.device.host}"

    @property
    def device_version(self) -> str | None:
        """Get device firmware version."""
        return self.device.firmware_version

    @property
    def last_update_time(self) -> float | None:
        """Get timestamp of last successful update."""
        return self._last_update_time

    @property
    def entry(self):
        """Get config entry (alias for config_entry)."""
        return self.config_entry

    @property
    def device_state(self) -> DeviceState | None:
        """Get current device state."""
        return self._device_state

    @property
    def device_brightness_percent(self) -> int | None:
        """Get device brightness as a 0-100 percentage of the firmware range."""
        if self._device_brightness is None:
            return None
        return brightness_to_percent(self._device_brightness, self._brightness_range)

    @property
    def is_active(self) -> bool:
        """Return True when the display is active (not paused/sleeping)."""
        return not self._paused

    @property
    def space_info(self) -> SpaceInfo | None:
        """Get device storage info."""
        return self._space_info

    def get_store(self) -> GeekMagicStore | None:
        """Get global views store."""
        return self._get_store()

    def set_current_screen(self, index: int) -> None:
        """Set current screen index."""
        self._current_screen = index

    @property
    def display_mode(self) -> str:
        """Get current display mode ('custom' or 'builtin')."""
        return self._display_mode

    @property
    def builtin_theme(self) -> int:
        """Get current builtin theme number when in builtin mode."""
        return self._builtin_theme

    def set_display_mode(self, mode: str, value: int = 0) -> None:
        """Set display mode.

        Args:
            mode: Either 'custom' or 'builtin'
            value: For 'custom', the view index. For 'builtin', the theme number.
        """
        # An explicit choice of what to show ends a timed show_view
        self.cancel_hold()
        self._notification_restore_builtin_theme = None
        self._display_mode = mode
        self._invalidate_push()
        if mode == "builtin":
            self._builtin_theme = value
            self._custom_display_requested = False
            # The built-in gets a full cycle interval before View Cycling
            # moves on, not whatever was left of the previous view's.
            self._last_screen_change = time.monotonic()
        else:
            # Custom mode - value is view index
            self._current_screen = value
            self._last_screen_change = time.monotonic()
            self._custom_display_requested = True

    async def async_set_brightness(self, brightness: float) -> None:
        """Set display brightness.

        Args:
            brightness: Brightness percentage 0-100, scaled up on firmware whose
                range goes past 100 (see ``brightness_from_percent``)
        """
        raw = brightness_from_percent(brightness, self._brightness_range)
        await self.device.set_brightness(raw)
        self._device_brightness = raw

    @property
    def _brightness_range(self) -> tuple[int, int]:
        """Raw brightness range accepted by the firmware."""
        try:
            low, high = self.device.capabilities.brightness_range
            return int(low), int(high)
        except (AttributeError, TypeError, ValueError):
            return 0, 100

    @property
    def _brightness_floor(self) -> int:
        """Lowest brightness the firmware accepts (screen effectively dark)."""
        return self._brightness_range[0]

    @property
    def _resume_heal_brightness(self) -> int:
        """Raw brightness applied by the resume fallback, clamped to the firmware max."""
        return min(DEFAULT_RESUME_BRIGHTNESS, self._brightness_range[1])

    async def async_set_active(self, active: bool) -> None:
        """Pause or resume the render/upload cycle.

        When paused: stores current brightness, dims screen to 0, and skips
        all rendering and uploading until resumed. Intended for presence-based
        automation (turn off when room is empty).

        When resumed: restores brightness and triggers an immediate refresh.
        If the pause state was restored after an HA restart (which wipes the
        remembered pre-pause brightness), falls back to
        DEFAULT_RESUME_BRIGHTNESS so the display never stays dark while
        reporting itself active.

        Args:
            active: True to resume, False to pause/sleep
        """
        if active:
            self._paused = False
            self._invalidate_push()
            restore = self._pre_pause_brightness
            self._pre_pause_brightness = None
            if restore is None and self._needs_resume_heal:
                current = self._device_brightness
                if current is None or current <= self._brightness_floor:
                    restore = self._resume_heal_brightness
            self._needs_resume_heal = False
            if restore is not None:
                await self.device.set_brightness(restore)
                self._device_brightness = restore
            _LOGGER.debug("Display activated, triggering refresh")
            await self.async_request_refresh()
        else:
            if not self._paused:
                current = self._device_brightness
                # Only remember a brightness the screen was actually visible
                # at; a floor-level reading is either our own dimmed state or
                # already the lowest the firmware allows, so resuming without
                # a stored value simply leaves it untouched.
                if current is not None and current > self._brightness_floor:
                    self._pre_pause_brightness = current
            await self.device.set_brightness(0)
            self._device_brightness = self._brightness_floor
            self._paused = True
            _LOGGER.debug("Display paused (pre-pause brightness: %s)", self._pre_pause_brightness)
            # Out-of-cycle notification: the preview has not changed, so
            # clear the flag left over from the last render first.
            self._preview_just_updated = False
            self.async_update_listeners()

    async def _async_dim_restored_display(self) -> None:
        """Best-effort dim of a display whose paused state was just restored."""
        try:
            await self.device.set_brightness(0)
            self._device_brightness = self._brightness_floor
        except Exception as err:
            _LOGGER.debug("Could not dim display while restoring paused state: %s", err)

    @callback
    def async_restore_paused(self) -> None:
        """Re-enter the paused state after a Home Assistant restart.

        Called by the Active switch when it restores an "off" state. The
        pre-restart brightness is unknown, so the next resume is flagged to
        fall back to DEFAULT_RESUME_BRIGHTNESS. The dim runs as a background
        task so entity setup never blocks on an unreachable device.
        """
        self._paused = True
        self._needs_resume_heal = True
        self.hass.async_create_task(self._async_dim_restored_display())
        self._preview_just_updated = False  # Out-of-cycle: the preview has not changed
        self.async_update_listeners()

    async def async_refresh_display(self) -> None:
        """Force an immediate display refresh.

        If we were in builtin mode, this switches back to custom mode
        and ensures the device is in custom image mode.
        """
        async with self._device_mode_lock:
            leaving_builtin = self._display_mode == "builtin"
            self._custom_display_requested = True
            # A manual refresh always re-pushes the frame, even if the theme
            # switch below fails
            self._invalidate_push()

            # Ensure device is in custom image mode. Builtin mode is left
            # only once the device took it: a theme switch that fails must
            # not leave the coordinator rendering to a screen nobody sees
            # (as in ``_async_leave_builtin_mode``).
            await self.device.set_theme_custom()
            if leaving_builtin:
                _LOGGER.debug("Switching from builtin to custom mode")
                self._display_mode = "custom"

        # A manual refresh bypasses the forecast and picture caches
        get_forecast_cache(self.hass).invalidate()
        get_image_cache(self.hass).invalidate()
        get_radar_cache(self.hass).invalidate()
        await self.async_request_refresh()

    async def async_reload_views(self, *, preserve_display_mode: bool = False) -> None:
        """Reload views from store and refresh display.

        Call this when a global view's content has been updated.
        """
        self._setup_screens()
        if self.options.get(CONF_ASSIGNED_VIEWS) and not preserve_display_mode:
            self._display_mode = "custom"
            self._custom_display_requested = True
        self._invalidate_push()
        await self.async_request_refresh()
