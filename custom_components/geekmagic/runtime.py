"""Runtime state shared by the websocket API and the AI tools.

The coordinator lookup, the view-change fan-out and the preview's fetch
bound belong to the integration's running state, not to the websocket
layer that happens to expose them. ``ai/`` needs all three and must not
reach into ``websocket.py`` for them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.util.hass_dict import HassKey

from .const import CONF_ASSIGNED_VIEWS, DOMAIN

if TYPE_CHECKING:
    from collections.abc import Mapping

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .coordinator import GeekMagicCoordinator
    from .store import GeekMagicStore

type GeekMagicConfigEntry = ConfigEntry[GeekMagicCoordinator]

STORE_KEY: HassKey[GeekMagicStore] = HassKey(f"{DOMAIN}_store")

# Upper bound, in seconds, for each camera snapshot and album-art fetch of a
# preview render. Shorter than the device's: the user is waiting on the
# editor, and a slow picture should cost them the picture (placeholder or
# text fallback), not the preview.
PREVIEW_IMAGE_TIMEOUT = 5


def get_store(hass: HomeAssistant) -> GeekMagicStore | None:
    """Return the global view store, or None when the domain is not set up."""
    return hass.data.get(STORE_KEY)


def update_entry_options(
    hass: HomeAssistant,
    entry: ConfigEntry,
    updates: Mapping[str, Any] | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Merge option updates into ``entry.options`` and persist via Home Assistant."""
    new_options: dict[str, Any] = {**entry.options}
    if updates:
        new_options.update(updates)
    if kwargs:
        new_options.update(kwargs)
    hass.config_entries.async_update_entry(entry, options=new_options)
    return new_options


def get_coordinator(hass: HomeAssistant, entry_id: str) -> GeekMagicCoordinator | None:
    """The running coordinator of ``entry_id``, or None when there is none."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        return None
    return getattr(entry, "runtime_data", None)


def iter_coordinators(hass: HomeAssistant) -> list[GeekMagicCoordinator]:
    """Return all running coordinators across loaded GeekMagic config entries."""
    return [
        coordinator
        for entry in hass.config_entries.async_entries(DOMAIN)
        if (coordinator := getattr(entry, "runtime_data", None)) is not None
    ]


async def notify_coordinators_of_view_change(hass: HomeAssistant, view_id: str) -> None:
    """Tell every coordinator showing ``view_id`` that it changed."""
    for coordinator in iter_coordinators(hass):
        assigned = coordinator.options.get(CONF_ASSIGNED_VIEWS, [])
        if view_id in assigned:
            # Reload views from store and refresh display
            await coordinator.async_reload_views()
