"""Binary sensor entities for GeekMagic integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from ..const import DOMAIN, MODEL_MAX
from .base import GeekMagicEntity

if TYPE_CHECKING:
    from ..coordinator import GeekMagicCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up GeekMagic binary sensor entities."""
    coordinator: GeekMagicCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[BinarySensorEntity] = []
    if coordinator.device.model == MODEL_MAX:
        entities.append(GeekMagicScreenAsleepBinarySensor(coordinator))

    if entities:
        async_add_entities(entities)


class GeekMagicScreenAsleepBinarySensor(GeekMagicEntity, BinarySensorEntity):
    """Diagnostic binary sensor reporting whether SmallTV-Max backlight is asleep."""

    _attr_name = "Screen Asleep"
    _attr_icon = "mdi:sleep"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: GeekMagicCoordinator) -> None:
        """Initialize screen asleep binary sensor."""
        super().__init__(coordinator, "screen_asleep")

    @property
    def is_on(self) -> bool | None:
        """Return True when the device backlight is off/asleep."""
        state = self.coordinator.device_state
        return state.asleep if state is not None else None
