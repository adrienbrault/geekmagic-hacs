"""Finding the views and displays the tools are asked about, and saving a view.

Views by id or name, displays by entry id or name (an error lists what
there is), and saving a view as the panel's websocket commands do:
through the store, then telling the coordinators that show it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from ..const import DOMAIN
from ..runtime import get_coordinator, notify_coordinators_of_view_change
from ..runtime import get_store as runtime_get_store

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from ..store import GeekMagicStore


def get_store(hass: HomeAssistant) -> GeekMagicStore:
    store = runtime_get_store(hass)
    if store is None:
        raise HomeAssistantError("GeekMagic is not set up")
    return store


def find_view(hass: HomeAssistant, ref: str) -> dict[str, Any]:
    """A view by id, or by name when no id matches (case and spaces ignored, as the actions do)."""
    store = get_store(hass)
    if view := store.get_view(ref):
        return view
    wanted = ref.strip().casefold()
    matches = [v for v in store.views.values() if v.get("name", "").strip().casefold() == wanted]
    if len(matches) == 1:
        return matches[0]
    if matches:
        ids = ", ".join(
            f"{v['id']} ({v.get('layout')}, widgets: {len(v.get('widgets', []))})" for v in matches
        )
        raise HomeAssistantError(f'Several views are named "{ref}"; use an id: {ids}')
    known = ", ".join(f"{v['id']} ({v.get('name')})" for v in store.get_views_list()) or "none"
    raise HomeAssistantError(f'No view "{ref}". Views: {known}')


def find_display(hass: HomeAssistant, ref: str) -> ConfigEntry:
    """A display's config entry by entry id, or by name (case-insensitive)."""
    entries = hass.config_entries.async_entries(DOMAIN)
    for entry in entries:
        if entry.entry_id == ref:
            return entry
    matches = [e for e in entries if display_name(hass, e).lower() == ref.lower()]
    if len(matches) == 1:
        return matches[0]
    known = ", ".join(f"{e.entry_id} ({display_name(hass, e)})" for e in entries) or "none"
    raise HomeAssistantError(f'No single display "{ref}". Displays: {known}')


def display_name(hass: HomeAssistant, entry: ConfigEntry) -> str:
    coordinator = get_coordinator(hass, entry.entry_id)
    return coordinator.device_name if coordinator else entry.title


async def async_save_view(hass: HomeAssistant, view_id: str, **updates: Any) -> None:
    await get_store(hass).async_update_view(view_id, **updates)
    await notify_coordinators_of_view_change(hass, view_id)
