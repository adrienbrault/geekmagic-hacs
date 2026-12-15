"""Which views a display cycles through, and which one it shows now."""

from __future__ import annotations

from typing import Any, ClassVar

import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from ...const import (
    CONF_ENABLE_ANIMATIONS,
    CONF_SCREEN_CYCLE_INTERVAL,
    CONF_SKIPPED_VIEWS,
    DEFAULT_ENABLE_ANIMATIONS,
    DEFAULT_SCREEN_CYCLE_INTERVAL,
)
from ...runtime import get_coordinator
from ...services import with_assigned_views
from ...view import build_layout
from ..lookup import display_name, find_display, find_view, get_store
from ..report import animations_switch, display_settings
from .base import GeekMagicTool


def _showing_note(options: Any, view: dict[str, Any], switch: str | None = None) -> str:
    """How long a display just switched to ``view`` stays on it, and how it shows it."""
    cycle = options.get(CONF_SCREEN_CYCLE_INTERVAL, DEFAULT_SCREEN_CYCLE_INTERVAL)
    skipped = set(options.get(CONF_SKIPPED_VIEWS, []))
    cycled = [v for v in options.get("assigned_views", []) if v not in skipped]
    if cycle and any(v != view.get("id") for v in cycled):
        note = f"on screen now for {cycle} s, then it cycles on through its {len(cycled)} views"
        if view.get("id") in skipped:
            note += " (this one is skipped from View Cycling: it won't come back on its own)"
    else:
        note = "on screen now, until something else is shown (it doesn't cycle)"
    animations = options.get(CONF_ENABLE_ANIMATIONS, DEFAULT_ENABLE_ANIMATIONS)
    if not animations and build_layout(view).has_animated_widgets():
        note += f"; {switch or 'its Animations switch'} is off, so it shows the view's first frame"
    return note


class AssignViewsTool(GeekMagicTool):
    """Change the views a display cycles through, and switch to one."""

    name = "geekmagic__assign_views"
    title = "Assign views to a GeekMagic display"
    hints: ClassVar[dict[str, bool]] = {"idempotent": True}
    description = (
        "Change the views a GeekMagic display cycles through: add appends views (those "
        "already there are skipped), remove takes views off, or views replaces the whole list, "
        "in order. show then switches the display to one of its views now, and says how long "
        "it stays there."
    )
    parameters = vol.Schema(
        {
            vol.Required("display", description="Display id or name"): str,
            vol.Optional("add", description="View ids or names to append"): [str],
            vol.Optional("remove", description="View ids or names to take off"): [str],
            vol.Optional("views", description="View ids or names: the whole new list, in order"): [
                str
            ],
            vol.Optional("show", description="View id or name to show now"): str,
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        entry = find_display(hass, args["display"])
        changes_list = any(k in args for k in ("add", "remove"))
        if "views" in args and changes_list:
            raise HomeAssistantError("Give views (the whole list) or add/remove, not both")
        if "views" not in args and not changes_list:
            raise HomeAssistantError(
                "Give add, remove or views (geekmagic__show_view switches without changing "
                "the list)"
            )
        assigned = list(entry.options.get("assigned_views", []))
        if "views" in args:
            assigned = [find_view(hass, ref)["id"] for ref in args["views"]]
        for ref in args.get("remove", []):
            # A view deleted elsewhere is still taken off by its id
            view_id = ref if ref in assigned else find_view(hass, ref)["id"]
            assigned = [v for v in assigned if v != view_id]
        for ref in args.get("add", []):
            assigned.append(find_view(hass, ref)["id"])
        assigned = list(dict.fromkeys(assigned))

        coordinator = get_coordinator(hass, entry.entry_id)
        show = find_view(hass, args["show"])["id"] if "show" in args else None
        if show is not None and show not in assigned:
            raise HomeAssistantError(
                f"Nothing changed: show {args['show']} isn't in the display's new list"
            )
        if show is not None and coordinator is None:
            raise HomeAssistantError(
                f"Nothing changed: {entry.title} isn't connected ({entry.state.value})"
            )
        # Skipped views taken off the display aren't skipped when added back
        hass.config_entries.async_update_entry(
            entry, options=with_assigned_views(entry.options, assigned)
        )
        if show is not None and coordinator is not None:
            # Apply the updated options directly so async_show_view never
            # races with the background options update listener.
            coordinator.update_options(dict(entry.options))
            coordinator.async_notify_options_changed()
            await coordinator.async_show_view(show)
        store = get_store(hass)
        skipped = set(entry.options.get(CONF_SKIPPED_VIEWS, []))
        result = {
            "display_id": entry.entry_id,
            "name": display_name(hass, entry),
            "assigned_views": [
                {"view_id": view_id, "name": (store.get_view(view_id) or {}).get("name")}
                | ({"skipped": True} if view_id in skipped else {})
                for view_id in assigned
            ],
            "current_view_id": coordinator.current_view_id if coordinator else None,
            **display_settings(entry.options),
        }
        if show is not None:
            result["showing"] = _showing_note(
                entry.options, find_view(hass, show), animations_switch(hass, entry)
            )
        return result


class ShowViewTool(GeekMagicTool):
    """Switch a display to one of its views now."""

    name = "geekmagic__show_view"
    title = "Show a view on a GeekMagic display"
    # Switches what the screen shows; loses nothing
    hints: ClassVar[dict[str, bool]] = {"destructive": False, "idempotent": True}
    description = (
        "Switch a GeekMagic display to one of its assigned views now, and say how long it "
        "stays there."
    )
    parameters = vol.Schema(
        {
            vol.Required("display", description="Display id or name"): str,
            vol.Required("view", description="View id or name"): str,
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        entry = find_display(hass, args["display"])
        view = find_view(hass, args["view"])
        coordinator = get_coordinator(hass, entry.entry_id)
        if coordinator is None:
            raise HomeAssistantError(f"{entry.title} isn't connected ({entry.state.value})")
        try:
            await coordinator.async_show_view(view["id"])
        except ValueError as err:
            raise HomeAssistantError(
                f"{err}. Assign it first with geekmagic__assign_views"
            ) from err
        return {
            "display_id": entry.entry_id,
            "current_view_id": coordinator.current_view_id,
            "showing": _showing_note(entry.options, view, animations_switch(hass, entry)),
            **display_settings(entry.options),
        }
