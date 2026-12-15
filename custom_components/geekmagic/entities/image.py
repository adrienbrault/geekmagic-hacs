"""Image platform for GeekMagic display preview."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from homeassistant.components.image import ImageEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .base import GeekMagicEntity

if TYPE_CHECKING:
    from ..coordinator import GeekMagicCoordinator
    from ..runtime import GeekMagicConfigEntry

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GeekMagicConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up GeekMagic image from a config entry."""
    coordinator = entry.runtime_data

    _LOGGER.debug("Setting up GeekMagic image for %s", entry.data.get(CONF_HOST))
    async_add_entities([GeekMagicPreviewImage(hass, coordinator, entry)])


class GeekMagicPreviewImage(GeekMagicEntity, ImageEntity):
    """Image entity showing the GeekMagic display preview.

    Follows what the device shows: the coordinator stores every render the
    device accepted, and the entity bumps its state only when that image changed
    (preview_just_updated=True). A changed screen (clock tick, new sensor
    value, config change) reaches the preview within one refresh interval,
    while an unchanged screen causes no state write or image re-fetch.
    """

    _attr_name = "Display Preview"
    _attr_content_type = "image/png"
    # Disable state polling - the coordinator listener signals new images
    _attr_should_poll = False

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: GeekMagicCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the image entity."""
        if coordinator.config_entry is None:
            coordinator.config_entry = entry
        GeekMagicEntity.__init__(self, coordinator, "preview")
        ImageEntity.__init__(self, hass)
        self._entry = entry

        # Set initial timestamp
        if coordinator.last_image is not None:
            self._attr_image_last_updated = dt_util.utcnow()

        _LOGGER.debug(
            "Initialized GeekMagic image %s",
            self._attr_unique_id,
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator.

        Only updates state when preview_just_updated is True (the last cycle
        rendered a different image). Unchanged renders, paused or built-in
        mode cycles and out-of-cycle notifications leave the state alone.
        """
        if self.coordinator.preview_just_updated and self.coordinator.last_image is not None:
            self._attr_image_last_updated = dt_util.utcnow()
            self._cached_image = None
            self.async_write_ha_state()

    async def async_image(self) -> bytes | None:
        """Return the current display preview image."""
        image = self.coordinator.last_image
        if image is not None:
            return image

        _LOGGER.debug(
            "Image %s: No image available yet",
            self._attr_unique_id,
        )
        return None

    @property
    def available(self) -> bool:
        """Return True if an image has been generated."""
        return self.coordinator.last_image is not None
