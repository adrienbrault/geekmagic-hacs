"""Listing views and displays; creating, copying, changing and deleting views."""

from __future__ import annotations

from typing import Any, ClassVar

import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from ...const import (
    CONF_CUSTOM_SLOTS,
    CONF_SKIPPED_VIEWS,
    CONF_VIEW_OVERRIDES,
    DOMAIN,
    LAYOUT_CUSTOM,
    LAYOUT_GRID_2X2,
    THEME_WATCHOS,
)
from ...layouts.custom import validate_custom_slots
from ...websocket import _get_coordinator
from ...widgets import stored_slot
from ..lookup import async_save_view, display_name, find_view, get_store
from ..report import async_report, display_settings
from ..validation import (
    layout_theme_errors,
    raise_errors,
    slot_widget,
    widget_entity,
    widget_from_args,
)
from .base import GeekMagicTool, ReadOnlyTool
from .widgets import WIDGET_ARGS


class GetViewsTool(ReadOnlyTool):
    """Every view and every display, or one view in full."""

    name = "geekmagic__get_views"
    title = "List GeekMagic views and displays"
    description = (
        "List every GeekMagic view (its layout, theme, and each slot's widget type and entity) "
        "and every display (its assigned views, the view on screen, whether it is online, "
        "cycle_seconds between views (0: no cycling), whether it plays animations). "
        "With view, return that view in full instead: every widget with its options and html "
        "template."
    )
    parameters = vol.Schema(
        {vol.Optional("view", description="View id or name, to read that view in full"): str}
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        entries = hass.config_entries.async_entries(DOMAIN)

        def shown_on(view_id: str) -> list[str]:
            return [
                display_name(hass, e)
                for e in entries
                if view_id in e.options.get("assigned_views", [])
            ]

        if ref := args.get("view"):
            view = find_view(hass, ref)
            full = {k: v for k, v in view.items() if k not in ("created_at", "updated_at")}
            return {"view": full, "assigned_to": shown_on(view["id"])}

        views = [
            {
                "view_id": view["id"],
                "name": view.get("name"),
                "layout": view.get("layout"),
                **(
                    {CONF_CUSTOM_SLOTS: slots}
                    if view.get("layout") == LAYOUT_CUSTOM
                    and (slots := view.get(CONF_CUSTOM_SLOTS))
                    else {}
                ),
                "theme": view.get("theme"),
                "widgets": [
                    {"slot": stored_slot(w), "type": w.get("type")}
                    | ({"entity_id": entity_id} if (entity_id := widget_entity(w)) else {})
                    for w in view.get("widgets", [])
                ],
                "assigned_to": shown_on(view["id"]),
            }
            for view in get_store(hass).get_views_list()
        ]
        displays = []
        for entry in entries:
            coordinator = _get_coordinator(hass, entry.entry_id)
            options = coordinator.options if coordinator else entry.options
            displays.append(
                {
                    "display_id": entry.entry_id,
                    "name": display_name(hass, entry),
                    "online": bool(coordinator and coordinator.last_update_success),
                    "assigned_views": options.get("assigned_views", []),
                    # Assigned, but View Cycling steps over them (shown only on request)
                    "skipped_views": options.get(CONF_SKIPPED_VIEWS, []),
                    **(
                        {"view_overrides": overrides}
                        if (overrides := options.get(CONF_VIEW_OVERRIDES))
                        else {}
                    ),
                    "current_view_id": coordinator.current_view_id if coordinator else None,
                    **display_settings(options),
                }
            )
        return {"views": views, "displays": displays}


class CreateViewTool(GeekMagicTool):
    """Create a view, with its widgets."""

    name = "geekmagic__create_view"
    title = "Create a GeekMagic view"
    hints: ClassVar[dict[str, bool]] = {"destructive": False}
    description = (
        "Create a GeekMagic view with a layout, a theme and, best, all its widgets in one call. "
        "Widgets are checked together: if one is wrong, nothing is created and every problem "
        "is listed. Returns the render (see geekmagic__render_view). A new view shows nowhere "
        "until it is assigned to a display (geekmagic__assign_views)."
    )
    parameters = vol.Schema(
        {
            vol.Required("name", description="View name"): str,
            vol.Optional("layout", description="Layout id (default grid_2x2)"): str,
            vol.Optional(
                "custom_slots",
                description="For layout='custom': list of normalized [x, y, w, h] rects in 0..1",
            ): list,
            vol.Optional("theme", description="Theme id (default watchos)"): str,
            vol.Optional(
                "widgets",
                description=f"Widgets, one per slot, as geekmagic__set_widget takes them: "
                f"[{WIDGET_ARGS}, ...]",
            ): [dict],
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        layout = args.get("layout", LAYOUT_GRID_2X2)
        theme = args.get("theme", THEME_WATCHOS)
        custom_slots = args.get(CONF_CUSTOM_SLOTS)
        errors = layout_theme_errors(layout, theme)
        # Save what the rects validate to, not what was asked for: a rect
        # past the edge is clamped, and the view renders what it stored.
        if custom_slots is not None and (
            cleaned := validate_custom_slots(custom_slots, "", errors)
        ):
            custom_slots = cleaned
        raise_errors(errors, "View not created")
        view_shape: dict[str, Any] = {"layout": layout}
        if custom_slots is not None:
            view_shape[CONF_CUSTOM_SLOTS] = custom_slots
        widgets: list[dict[str, Any]] = []
        for index, item in enumerate(args.get("widgets") or []):
            where = f"widgets[{index}]."
            if not isinstance(item, dict):
                errors.append(f"{where[:-1]}: expected a widget, as geekmagic__set_widget takes it")
            elif widget := widget_from_args(hass, view_shape, item, errors, where):
                if slot_widget({"widgets": widgets}, widget["slot"]) is not None:
                    errors.append(f"{where}slot: slot {widget['slot']} has two widgets")
                widgets.append(widget)
        raise_errors(errors, "View not created")
        widgets.sort(key=lambda w: w["slot"])
        store = get_store(hass)
        view_id = await store.async_create_view(
            name=args["name"],
            layout=layout,
            theme=theme,
            widgets=widgets,
            custom_slots=custom_slots,
        )
        view = store.get_view(view_id)
        assert view is not None
        return await async_report(hass, view, render=bool(widgets))


class DuplicateViewTool(GeekMagicTool):
    """Copy a view, to rework it without touching the original."""

    name = "geekmagic__duplicate_view"
    title = "Duplicate a GeekMagic view"
    hints: ClassVar[dict[str, bool]] = {"destructive": False}
    description = (
        "Copy a GeekMagic view (layout, theme and widgets), for a large rework of a view a "
        "display shows: edit the copy, then assign it in the original's place. For small "
        "changes, try them with geekmagic__render_view instead."
    )
    parameters = vol.Schema(
        {
            vol.Required("view", description="View id or name to copy"): str,
            vol.Optional("name", description='Name of the copy (default "<name> (Copy)")'): str,
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        source = find_view(hass, args["view"])
        store = get_store(hass)
        view_id = await store.async_duplicate_view(source["id"], args.get("name"))
        view = store.get_view(view_id) if view_id else None
        assert view is not None
        return await async_report(hass, view, render=False)


class UpdateViewTool(GeekMagicTool):
    """Rename a view, or change its layout or theme."""

    name = "geekmagic__update_view"
    title = "Update a GeekMagic view"
    hints: ClassVar[dict[str, bool]] = {"idempotent": True}
    description = (
        "Rename a GeekMagic view or change its layout or theme. Widgets keep their slot "
        "numbers; those beyond the new layout's slots are kept but hidden. Returns the render "
        "when the layout or theme changed."
    )
    parameters = vol.Schema(
        {
            vol.Required("view", description="View id or name"): str,
            vol.Optional("name", description="New name"): str,
            vol.Optional("layout", description="New layout id"): str,
            vol.Optional(
                "custom_slots",
                description="For layout='custom': list of normalized [x, y, w, h] rects in 0..1",
            ): list,
            vol.Optional("theme", description="New theme id"): str,
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        view = find_view(hass, args["view"])
        errors = layout_theme_errors(args.get("layout"), args.get("theme"))
        updates = {k: args[k] for k in ("name", "layout", "theme", CONF_CUSTOM_SLOTS) if k in args}
        if (raw_slots := updates.get(CONF_CUSTOM_SLOTS)) is not None and (
            cleaned := validate_custom_slots(raw_slots, "", errors)
        ):
            updates[CONF_CUSTOM_SLOTS] = cleaned
        raise_errors(errors)
        await async_save_view(hass, view["id"], **updates)
        return await async_report(hass, view, render=bool(set(updates) - {"name"}))


class DeleteViewTool(GeekMagicTool):
    """Delete a view no display shows."""

    name = "geekmagic__delete_view"
    title = "Delete a GeekMagic view"
    description = (
        "Delete a GeekMagic view that no display has assigned (take it off first with "
        "geekmagic__assign_views remove). Only delete views you created in this conversation "
        "or that the user asked you to delete."
    )
    parameters = vol.Schema({vol.Required("view", description="View id or name"): str})

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        view = find_view(hass, args["view"])
        if displays := [
            display_name(hass, entry)
            for entry in hass.config_entries.async_entries(DOMAIN)
            if view["id"] in entry.options.get("assigned_views", [])
        ]:
            raise HomeAssistantError(
                f'"{view.get("name")}" is assigned to {", ".join(displays)}: take it off '
                "first with geekmagic__assign_views (remove)"
            )
        await get_store(hass).async_delete_view(view["id"])
        return {"deleted": view["id"], "name": view.get("name")}
