"""Select entities for GeekMagic integration."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from ..const import DOMAIN, MODEL_MAX
from ..profiles import MAX_DEFAULT_BUZZER_PRESETS, MAX_STARTUP_SCREENS
from .base import GeekMagicEntity

if TYPE_CHECKING:
    from ..coordinator import GeekMagicCoordinator

_LOGGER = logging.getLogger(__name__)

# Prefix used to identify custom views in the combined select
CUSTOM_VIEW_PREFIX = ""  # No prefix - views shown by name directly


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up GeekMagic select entities."""
    coordinator: GeekMagicCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[SelectEntity] = [
        GeekMagicDisplaySelect(coordinator),
        GeekMagicRotationSelect(coordinator),
    ]
    if coordinator.device.model == MODEL_MAX:
        entities.extend(
            [
                GeekMagicStartupScreenSelect(coordinator),
                GeekMagicBuzzerProfileSelect(coordinator),
            ]
        )

    async_add_entities(entities)


class GeekMagicDisplaySelect(GeekMagicEntity, SelectEntity):
    """Unified select entity for choosing what to display.

    Combines device built-in modes (Clock, Weather, System Info) with
    custom views configured in the integration. This provides a single
    control point for users to choose what appears on the display.

    Note: This entity intentionally does not update state during automatic
    view cycling to prevent spamming the recorder/logbook. State only updates
    when the user explicitly selects an option or when available options change.
    """

    _attr_name = "Display"
    _attr_icon = "mdi:monitor"

    def __init__(self, coordinator: GeekMagicCoordinator) -> None:
        """Initialize display select."""
        super().__init__(coordinator, "display")
        # Track last known options to detect when views are added/removed
        self._last_options: list[str] | None = None
        # Track builtin/custom so leaving a built-in mode (e.g. View
        # Cycling moving on, issue #126) does not leave the select stale
        self._last_display_mode: str | None = None
        # Explicit view changes from elsewhere (the panel) are written too
        self._last_selection_serial: int | None = None
        # Availability last written: the device going offline or coming
        # back must reach the state machine even when nothing else changed.
        self._last_available: bool | None = None

    def _get_custom_view_names(self) -> list[str]:
        """Get list of custom view names."""
        store = self.coordinator.get_store()
        if not store:
            return []

        assigned_views = self.coordinator.options.get("assigned_views", [])
        names = []
        for view_id in assigned_views:
            view = store.get_view(view_id)
            if view:
                names.append(view.get("name", view_id))
        return names

    def _get_builtin_modes(self) -> dict[str, int]:
        """Get built-in modes for the active device profile."""
        return self.coordinator.device.builtin_modes

    @property
    def options(self) -> list[str]:
        """Return all available display options.

        Built-in modes come first, followed by custom views.
        """
        options = list(self._get_builtin_modes().keys())
        options.extend(self._get_custom_view_names())
        return options or ["Clock"]

    @property
    def current_option(self) -> str | None:
        """Return currently selected display option."""
        # Check if coordinator is in builtin mode
        if self.coordinator.display_mode == "builtin":
            theme = self.coordinator.builtin_theme
            for mode_name, mode_theme in self._get_builtin_modes().items():
                if mode_theme == theme:
                    return mode_name
            return "Clock"

        # In custom mode - return current view name
        view_names = self._get_custom_view_names()
        if not view_names:
            # No custom views, default to Clock
            return "Clock"

        current_idx = self.coordinator.current_screen
        if 0 <= current_idx < len(view_names):
            return view_names[current_idx]

        return view_names[0] if view_names else "Clock"

    async def async_select_option(self, option: str) -> None:
        """Handle selection of a display option."""
        builtin_modes = self._get_builtin_modes()
        if option in builtin_modes:
            # Built-in mode selected - set device theme and enter builtin mode
            theme = builtin_modes[option]
            _LOGGER.debug("Switching to built-in mode: %s (theme=%d)", option, theme)
            await self.coordinator.async_set_builtin_mode(theme)
            # Don't refresh - just poll state to update UI
            await self.coordinator.async_request_refresh()
        else:
            # Custom view selected
            view_names = self._get_custom_view_names()
            if option in view_names:
                view_idx = view_names.index(option)
                _LOGGER.debug("Switching to custom view: %s (index=%d)", option, view_idx)
                await self.coordinator.async_show_view_index(view_idx)

        # Explicitly write state after user selection
        self.async_write_ha_state()

    def _handle_coordinator_update(self) -> None:
        """Handle coordinator update.

        Override to prevent state updates during automatic view cycling.
        This prevents spamming the recorder/logbook when cycle interval is enabled.
        State is only written when:
        - User explicitly selects an option (in async_select_option)
        - Available options change (views added/removed)
        - The display switches between a built-in mode and custom views
        - The entity becomes available or unavailable (device offline/back)
        """
        current_options = self.options
        display_mode = self.coordinator.display_mode
        selection_serial = self.coordinator.view_selection_serial
        available = self.available
        if (
            self._last_options is None
            or current_options != self._last_options
            or display_mode != self._last_display_mode
            or selection_serial != self._last_selection_serial
            or available != self._last_available
        ):
            # First update, options changed (views added/removed), the
            # display entered/left a built-in mode, or a view was shown on
            # request (e.g. from the panel), or availability changed -
            # update state
            self._last_options = current_options
            self._last_available = available
            self._last_display_mode = display_mode
            self._last_selection_serial = selection_serial
            self.async_write_ha_state()
        # Otherwise: do NOT write state (cycling doesn't trigger recorder)


# Rotation options mapping display name to degrees
ROTATION_OPTIONS = {
    "0°": 0,
    "90°": 90,
    "180°": 180,
    "270°": 270,
}


class GeekMagicRotationSelect(GeekMagicEntity, SelectEntity):
    """Select entity for display rotation.

    Allows rotating the display output in 90° increments.
    """

    _attr_name = "Display Rotation"
    _attr_icon = "mdi:rotate-right"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: GeekMagicCoordinator) -> None:
        """Initialize rotation select."""
        super().__init__(coordinator, "display_rotation")

    @property
    def options(self) -> list[str]:
        """Return rotation options (90°/270° omitted on non-square panels)."""
        cap = self.coordinator.device.capabilities
        if cap.width != cap.height:
            return ["0°", "180°"]
        return list(ROTATION_OPTIONS.keys())

    @property
    def current_option(self) -> str | None:
        """Return currently selected rotation."""
        current_rotation = self.coordinator.options.get("display_rotation", 0)
        for name, degrees in ROTATION_OPTIONS.items():
            if degrees == current_rotation:
                return name
        return "0°"

    async def async_select_option(self, option: str) -> None:
        """Handle rotation selection."""
        if option in ROTATION_OPTIONS:
            rotation = ROTATION_OPTIONS[option]
            _LOGGER.debug("Setting display rotation to %d degrees", rotation)
            new_options = {
                **self.coordinator.entry.options,
                "display_rotation": rotation,
            }
            self.hass.config_entries.async_update_entry(self.coordinator.entry, options=new_options)


class GeekMagicStartupScreenSelect(GeekMagicEntity, SelectEntity):
    """Select entity for SmallTV-Max boot startup screen."""

    _attr_name = "Startup Screen"
    _attr_icon = "mdi:power-settings"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: GeekMagicCoordinator) -> None:
        """Initialize startup screen select."""
        super().__init__(coordinator, "startup_screen")

    @property
    def options(self) -> list[str]:
        """Return available startup screen labels."""
        return list(MAX_STARTUP_SCREENS.keys())

    @property
    def current_option(self) -> str | None:
        """Return currently configured startup screen."""
        cfg = self.coordinator.max_config
        if not cfg or not cfg.startup_screen:
            return None
        for label, screen in MAX_STARTUP_SCREENS.items():
            if screen == cfg.startup_screen:
                return label
        return None

    async def async_select_option(self, option: str) -> None:
        """Set boot startup screen on SmallTV-Max."""
        screen = MAX_STARTUP_SCREENS.get(option)
        if screen is not None:
            await self.coordinator.async_set_max_startup_screen(screen)
            self.async_write_ha_state()


class GeekMagicBuzzerProfileSelect(GeekMagicEntity, SelectEntity):
    """Select entity for SmallTV-Max rotary-knob buzzer sound profile."""

    _attr_name = "Buzzer Profile"
    _attr_icon = "mdi:volume-medium"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: GeekMagicCoordinator) -> None:
        """Initialize buzzer profile select."""
        super().__init__(coordinator, "buzzer_profile")

    def _presets(self) -> dict[str, int]:
        cfg = self.coordinator.max_config
        if cfg and cfg.buzzer_presets:
            return cfg.buzzer_presets
        return MAX_DEFAULT_BUZZER_PRESETS

    @property
    def options(self) -> list[str]:
        """Return available buzzer profile names."""
        return list(self._presets().keys())

    @property
    def current_option(self) -> str | None:
        """Return currently selected buzzer profile."""
        cfg = self.coordinator.max_config
        if not cfg or cfg.buzzer_profile is None:
            return None
        for name, pid in self._presets().items():
            if pid == cfg.buzzer_profile:
                return name
        return None

    async def async_select_option(self, option: str) -> None:
        """Set buzzer profile on SmallTV-Max."""
        profile_id = self._presets().get(option)
        if profile_id is not None:
            await self.coordinator.async_set_max_buzzer_profile(profile_id)
            self.async_write_ha_state()
            # Refresh display to apply rotation
            await self.coordinator.async_refresh_display()
