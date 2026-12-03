"""Service handlers for GeekMagic Display."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN
from .coordinator import CONF_ASSIGNED_VIEWS
from .store import GeekMagicStore

_LOGGER = logging.getLogger(__name__)

SERVICE_ADD_VIEW_TO_ROTATION = "add_view_to_rotation"
SERVICE_REMOVE_VIEW_FROM_ROTATION = "remove_view_from_rotation"


def _get_store(hass: HomeAssistant) -> GeekMagicStore:
    """Return the global views store, or fail if GeekMagic is not set up."""
    store = hass.data.get(DOMAIN, {}).get("store")
    if not isinstance(store, GeekMagicStore):
        raise ServiceValidationError("GeekMagic is not set up")
    return store


def _resolve_view_id(store: GeekMagicStore, reference: str) -> str:
    """Resolve a view reference to its id.

    Accepts the internal view id or the display name shown in the rotation
    list. A name shared by more than one view is rejected: an action should
    never silently pick one of them.
    """
    reference = reference.strip()
    if not reference:
        raise ServiceValidationError("A view name or view id is required")

    if reference in store.views:
        return reference

    matches = [view_id for view_id, view in store.views.items() if view.get("name") == reference]
    if not matches:
        raise ServiceValidationError(f"View '{reference}' was not found")
    if len(matches) > 1:
        raise ServiceValidationError(
            f"View name '{reference}' is ambiguous; use the view id instead"
        )
    return matches[0]


def _entries_for_devices(hass: HomeAssistant, device_ids: list[str]) -> list[ConfigEntry]:
    """Map GeekMagic device ids to their config entries."""
    dev_reg = dr.async_get(hass)
    entries: dict[str, ConfigEntry] = {}

    for device_id in device_ids:
        device = dev_reg.async_get(device_id)
        if device is None:
            raise ServiceValidationError(f"Device '{device_id}' was not found")

        found = False
        for entry_id in device.config_entries:
            entry = hass.config_entries.async_get_entry(entry_id)
            if entry is None or entry.domain != DOMAIN:
                continue
            found = True
            entries.setdefault(entry_id, entry)

        if not found:
            raise ServiceValidationError(
                f"Device '{device_id}' does not belong to a GeekMagic config entry"
            )

    return list(entries.values())


def _update_rotation(hass: HomeAssistant, entry: ConfigEntry, view_id: str, *, add: bool) -> None:
    """Add or remove a view id in an entry's rotation, idempotently."""
    assigned = list(entry.options.get(CONF_ASSIGNED_VIEWS, []))

    if add:
        if view_id in assigned:
            _LOGGER.debug("View %s is already in the rotation of %s", view_id, entry.title)
            return
        assigned.append(view_id)
    else:
        if view_id not in assigned:
            _LOGGER.debug("View %s is not in the rotation of %s", view_id, entry.title)
            return
        assigned = [existing for existing in assigned if existing != view_id]

    new_options = {**entry.options, CONF_ASSIGNED_VIEWS: assigned}
    hass.config_entries.async_update_entry(entry, options=new_options)
    _LOGGER.debug(
        "%s view %s in the rotation of %s",
        "Added" if add else "Removed",
        view_id,
        entry.title,
    )


async def _async_update_rotation(hass: HomeAssistant, call: ServiceCall, *, add: bool) -> None:
    """Handle an add/remove view rotation service call."""
    view_reference = call.data.get("view")
    if not isinstance(view_reference, str):
        raise ServiceValidationError("A view name or view id is required")

    device_ids = call.data.get("device_id")
    if not device_ids:
        raise ServiceValidationError("At least one device is required")
    if not isinstance(device_ids, list):
        device_ids = [device_ids]

    view_id = _resolve_view_id(_get_store(hass), view_reference)
    entries = _entries_for_devices(hass, device_ids)

    for entry in entries:
        _update_rotation(hass, entry, view_id, add=add)

    # Options listeners apply the change to loaded displays; entries that are
    # not loaded pick it up when their setup succeeds.
    _LOGGER.debug(
        "%s view %s for %d GeekMagic device(s)",
        "Added" if add else "Removed",
        view_id,
        len(entries),
    )


def async_register_services(hass: HomeAssistant) -> None:
    """Register the rotation services."""

    async def async_handle_add_view_to_rotation(call: ServiceCall) -> None:
        await _async_update_rotation(hass, call, add=True)

    async def async_handle_remove_view_from_rotation(call: ServiceCall) -> None:
        await _async_update_rotation(hass, call, add=False)

    hass.services.async_register(
        DOMAIN,
        SERVICE_ADD_VIEW_TO_ROTATION,
        async_handle_add_view_to_rotation,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REMOVE_VIEW_FROM_ROTATION,
        async_handle_remove_view_from_rotation,
    )
