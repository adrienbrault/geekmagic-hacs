"""Global view storage for GeekMagic integration.

Views are stored centrally and can be assigned to multiple devices.
Uses Home Assistant's built-in Store class for persistence.
"""

from __future__ import annotations

import logging
from copy import deepcopy
from typing import TYPE_CHECKING, Any
from uuid import uuid4

if TYPE_CHECKING:
    from collections.abc import Callable

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    LAYOUT_CUSTOM,
    LAYOUT_GRID_2X2,
    LAYOUT_SLOT_COUNTS,
    THEME_OPTIONS,
    THEME_WATCHOS,
)
from .layouts.custom import validate_custom_slots
from .typography import default_font_settings, validate_font_settings

_LOGGER = logging.getLogger(__name__)

STORAGE_KEY = f"{DOMAIN}.views"
STORAGE_VERSION = 1
VALID_LAYOUTS: tuple[str, ...] = (*LAYOUT_SLOT_COUNTS, LAYOUT_CUSTOM)


def validate_view_fields(
    *,
    layout: Any = None,
    theme: Any = None,
    custom_slots: Any = None,
    effective_layout: Any = None,
    where: str = "",
) -> tuple[list[list[float]] | None, list[str]]:
    """Validate layout, theme, and custom_slots for a view write.

    Returns ``(cleaned_custom_slots, errors)``. ``custom_slots`` is only
    validated and retained when ``effective_layout`` (defaulting to
    ``layout``) is ``LAYOUT_CUSTOM``; preset layouts discard custom rects.
    """
    errors: list[str] = []
    if layout is not None and layout not in VALID_LAYOUTS:
        errors.append(f"{where}layout: one of {', '.join(VALID_LAYOUTS)}")
    if theme is not None and theme not in THEME_OPTIONS:
        errors.append(f"{where}theme: one of {', '.join(THEME_OPTIONS)}")
    target_layout = effective_layout if effective_layout is not None else layout
    cleaned_slots: list[list[float]] | None = None
    if custom_slots is not None and target_layout == LAYOUT_CUSTOM:
        cleaned_slots = validate_custom_slots(custom_slots, where, errors)
    return cleaned_slots, errors


class GeekMagicStore:
    """Store for global views shared across all GeekMagic devices."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the store.

        Args:
            hass: Home Assistant instance
        """
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._data: dict[str, Any] = {"views": {}}
        self._listeners: list[Callable[[], None]] = []

    async def async_load(self) -> None:
        """Load stored data from disk."""
        data = await self._store.async_load()
        if data:
            self._data = data
            _LOGGER.debug("Loaded %d views from storage", len(self.views))
        else:
            _LOGGER.debug("No existing views in storage, starting fresh")

    async def async_save(self) -> None:
        """Save current data to disk."""
        await self._store.async_save(self._data)
        self._notify_listeners()

    def _notify_listeners(self) -> None:
        """Notify all listeners of data change."""
        # A listener may remove itself (or another) from the callback, so
        # iterate a copy: mutating the list mid-loop skips or re-runs entries.
        for listener in list(self._listeners):
            try:
                listener()
            except Exception:
                _LOGGER.exception("Error notifying store listener")

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Add a listener for store updates.

        Args:
            listener: Callback to invoke on updates

        Returns:
            Function to remove the listener (idempotent: calling it twice
            is fine, as a caller may both tear down and let GC do it)
        """
        self._listeners.append(listener)

        def remove_listener() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return remove_listener

    @property
    def views(self) -> dict[str, dict[str, Any]]:
        """Get all views."""
        return self._data.get("views", {})

    @property
    def font_settings(self) -> dict[str, Any]:
        """Return validated global typography settings, including for older stores."""
        try:
            return validate_font_settings(self._data.get("font_settings"))
        except (TypeError, ValueError):
            return default_font_settings()

    async def async_set_font_settings(self, settings: dict[str, Any]) -> bool:
        """Save settings if they changed. Return whether layouts need refreshing."""
        clean = validate_font_settings(settings)
        if clean == self.font_settings:
            return False
        self._data["font_settings"] = clean
        await self.async_save()
        return True

    def get_view(self, view_id: str) -> dict[str, Any] | None:
        """Get a specific view by ID.

        Args:
            view_id: View identifier

        Returns:
            View configuration or None if not found
        """
        return self.views.get(view_id)

    def get_views_list(self) -> list[dict[str, Any]]:
        """Get all views as a list, sorted by name.

        Returns:
            List of view configurations
        """
        views = list(self.views.values())
        views.sort(key=lambda v: v.get("name", "").lower())
        return views

    async def async_create_view(
        self,
        name: str,
        layout: str = LAYOUT_GRID_2X2,
        theme: str = THEME_WATCHOS,
        widgets: list[dict[str, Any]] | None = None,
        custom_slots: list[list[float]] | None = None,
    ) -> str:
        """Create a new view.

        Args:
            name: View display name
            layout: Layout type
            theme: Theme name
            widgets: List of widget configurations
            custom_slots: Optional normalized [x, y, w, h] rects for custom layouts

        Returns:
            ID of the created view
        """
        view_id = f"view_{uuid4().hex[:8]}"
        now = dt_util.utcnow().isoformat()

        entry: dict[str, Any] = {
            "id": view_id,
            "name": name,
            "layout": layout,
            "theme": theme,
            "widgets": widgets or [],
            "created_at": now,
            "updated_at": now,
        }
        # Rects belong to the custom layout alone: storing them on a preset
        # would have the view come back with rects a preset has no use for.
        if custom_slots is not None and layout == LAYOUT_CUSTOM:
            entry["custom_slots"] = custom_slots
        self._data["views"][view_id] = entry

        await self.async_save()
        _LOGGER.debug("Created view %s: %s", view_id, name)
        return view_id

    async def async_update_view(
        self,
        view_id: str,
        **updates: Any,
    ) -> bool:
        """Update an existing view.

        Args:
            view_id: View identifier
            **updates: Fields to update (name, layout, theme, widgets)

        Returns:
            True if view was updated, False if not found
        """
        if view_id not in self._data["views"]:
            _LOGGER.warning("Cannot update view %s: not found", view_id)
            return False

        view = self._data["views"][view_id]

        # Only update allowed fields
        allowed_fields = {"name", "layout", "theme", "widgets", "custom_slots"}
        for key, value in updates.items():
            if key in allowed_fields:
                if key == "custom_slots" and value is None:
                    view.pop("custom_slots", None)
                else:
                    view[key] = value
        # The layout the view now has decides (the loop above applied it):
        # rects mean something to the custom layout alone, so a view on a
        # preset never keeps them — not ones it already had, not ones this
        # update carried.
        if view.get("layout") != LAYOUT_CUSTOM:
            view.pop("custom_slots", None)

        view["updated_at"] = dt_util.utcnow().isoformat()

        await self.async_save()
        _LOGGER.debug("Updated view %s", view_id)
        return True

    async def async_delete_view(self, view_id: str) -> bool:
        """Delete a view.

        Args:
            view_id: View identifier

        Returns:
            True if view was deleted, False if not found
        """
        if view_id not in self._data["views"]:
            _LOGGER.warning("Cannot delete view %s: not found", view_id)
            return False

        del self._data["views"][view_id]
        await self.async_save()
        _LOGGER.debug("Deleted view %s", view_id)
        return True

    async def async_duplicate_view(self, view_id: str, new_name: str | None = None) -> str | None:
        """Duplicate an existing view.

        Args:
            view_id: View to duplicate
            new_name: Optional name for the copy

        Returns:
            ID of the new view, or None if source not found
        """
        source = self.get_view(view_id)
        if not source:
            _LOGGER.warning("Cannot duplicate view %s: not found", view_id)
            return None

        name = new_name or f"{source['name']} (Copy)"
        slots = source.get("custom_slots")
        return await self.async_create_view(
            name=name,
            layout=source["layout"],
            theme=source["theme"],
            # Deep: the copy shares nothing with the original, so editing
            # one view's widget options cannot reach into the other.
            widgets=deepcopy(source.get("widgets", [])),
            custom_slots=[list(r) for r in slots] if isinstance(slots, list) else None,
        )
