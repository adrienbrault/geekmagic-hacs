"""Runtime state shared by the websocket API and the AI tools.

The coordinator lookup, the view-change fan-out and the preview's fetch
bound belong to the integration's running state, not to the websocket
layer that happens to expose them. ``ai/`` needs all three and must not
reach into ``websocket.py`` for them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .coordinator import GeekMagicCoordinator

# Upper bound, in seconds, for each camera snapshot and album-art fetch of a
# preview render. Shorter than the device's: the user is waiting on the
# editor, and a slow picture should cost them the picture (placeholder or
# text fallback), not the preview.
PREVIEW_IMAGE_TIMEOUT = 5


def get_coordinator(hass: HomeAssistant, entry_id: str) -> GeekMagicCoordinator | None:
    """The running coordinator of ``entry_id``, or None when there is none."""
    data = hass.data.get(DOMAIN, {}).get(entry_id)
    if data and hasattr(data, "device"):
        return data
    return None


async def notify_coordinators_of_view_change(hass: HomeAssistant, view_id: str) -> None:
    """Tell every coordinator showing ``view_id`` that it changed."""
    for key, data in hass.data.get(DOMAIN, {}).items():
        if key == "store" or not hasattr(data, "device"):
            continue
        coordinator: GeekMagicCoordinator = data
        assigned = coordinator.options.get("assigned_views", [])
        if view_id in assigned:
            # Reload views from store and refresh display
            await coordinator.async_reload_views()
