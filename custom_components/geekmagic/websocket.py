"""WebSocket API for GeekMagic custom panel.

Provides commands for managing views, devices, and preview rendering.
"""

from __future__ import annotations

import base64
import logging
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_REFRESH_INTERVAL,
    CONF_SCREEN_CYCLE_INTERVAL,
    CONF_SKIPPED_VIEWS,
    CONF_VIEW_OVERRIDES,
    DEFAULT_REFRESH_INTERVAL,
    DEFAULT_SCREEN_CYCLE_INTERVAL,
    DOMAIN,
    LAYOUT_GRID_2X2,
    LAYOUT_NAMES,
    LAYOUT_SLOT_COUNTS,
    THEME_OPTIONS,
    THEME_WATCHOS,
)
from .problems import Problem, merge, view_problems
from .render_pipeline import async_render_view
from .runtime import (
    PREVIEW_IMAGE_TIMEOUT,
    get_coordinator,
    get_store,
    iter_coordinators,
    notify_coordinators_of_view_change,
)
from .services import (
    normalize_view_overrides,
    set_view_overrides,
    set_views_cycling,
    with_assigned_views,
)
from .store import validate_view_fields
from .typography import FONT_OPTIONS
from .view import LAYOUT_CLASSES, apply_view_overrides
from .widgets import WIDGET_TYPE_SCHEMAS

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .coordinator import GeekMagicCoordinator
    from .store import GeekMagicStore

_LOGGER = logging.getLogger(__name__)


def async_register_websocket_commands(hass: HomeAssistant) -> None:
    """Register all WebSocket commands.

    Every command is ``require_admin``. The panel that calls them is
    admin-only, but websocket commands are reachable by any logged-in
    user. They save views and render previews, and labels can hold Home
    Assistant templates, which core only lets admins render.
    """
    # Views
    websocket_api.async_register_command(hass, ws_views_list)
    websocket_api.async_register_command(hass, ws_views_get)
    websocket_api.async_register_command(hass, ws_views_create)
    websocket_api.async_register_command(hass, ws_views_update)
    websocket_api.async_register_command(hass, ws_views_delete)
    websocket_api.async_register_command(hass, ws_views_duplicate)

    # Devices
    websocket_api.async_register_command(hass, ws_devices_list)
    websocket_api.async_register_command(hass, ws_devices_assign_views)
    websocket_api.async_register_command(hass, ws_devices_show_view)
    websocket_api.async_register_command(hass, ws_devices_set_view_cycling)
    websocket_api.async_register_command(hass, ws_devices_set_view_overrides)

    # Preview
    websocket_api.async_register_command(hass, ws_preview_render)

    # Config
    websocket_api.async_register_command(hass, ws_get_config)
    websocket_api.async_register_command(hass, ws_set_font_settings)

    _LOGGER.debug("Registered GeekMagic WebSocket commands")


# =============================================================================
# Config Command
# =============================================================================


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "geekmagic/config"})
@callback
def ws_get_config(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Get full configuration for the panel."""
    connection.send_result(
        msg["id"],
        {
            "widget_types": WIDGET_TYPE_SCHEMAS,
            "layout_types": {
                k: {
                    "slots": v,
                    "name": LAYOUT_NAMES.get(k, k.replace("_", " ").title()),
                    "rects": _layout_rects(k),
                }
                for k, v in LAYOUT_SLOT_COUNTS.items()
            },
            "themes": dict(THEME_OPTIONS.items()),
            "fonts": FONT_OPTIONS,
            "font_settings": store.font_settings if (store := get_store(hass)) else None,
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "geekmagic/fonts/set",
        vol.Required("settings"): dict,
    }
)
@websocket_api.async_response
async def ws_set_font_settings(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save shared font choices and refresh displays using them."""
    if (store := _require_store(hass, connection, msg)) is None:
        return
    try:
        changed = await store.async_set_font_settings(msg["settings"])
    except (TypeError, ValueError) as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    if changed:
        for coordinator in iter_coordinators(hass):
            await coordinator.async_reload_views(preserve_display_mode=True)
    connection.send_result(msg["id"], {"settings": store.font_settings})


def _layout_rects(layout_type: str) -> list[list[float]]:
    """Slot rectangles as fractions ``[x, y, w, h]`` of the screen (default theme).

    For the panel's layout tiles; the preview returns the exact pixel rects
    for the view's own theme (padding and gap vary by theme).
    """
    layout = LAYOUT_CLASSES[layout_type]()
    size = float(layout.width)
    return [
        [
            round(x1 / size, 4),
            round(y1 / size, 4),
            round((x2 - x1) / size, 4),
            round((y2 - y1) / size, 4),
        ]
        for x1, y1, x2, y2 in (slot.rect for slot in layout.slots)
    ]


# =============================================================================
# View Commands
# =============================================================================


def _require_store(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> GeekMagicStore | None:
    """The view store, or None with the reason already sent to the caller.

    The integration is what puts it in ``hass.data``, so a command arriving
    before setup or after an unload must answer the connection rather than
    raise a KeyError into it.
    """
    if (store := get_store(hass)) is None:
        connection.send_error(
            msg["id"], "integration_not_loaded", "GeekMagic integration is not loaded"
        )
        return None
    return store


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "geekmagic/views/list"})
@callback
def ws_views_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Get all global views."""
    if (store := _require_store(hass, connection, msg)) is None:
        return
    connection.send_result(msg["id"], {"views": store.get_views_list()})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "geekmagic/views/get",
        vol.Required("view_id"): str,
    }
)
@callback
def ws_views_get(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Get a specific view configuration."""
    if (store := _require_store(hass, connection, msg)) is None:
        return
    view = store.get_view(msg["view_id"])
    if view:
        connection.send_result(msg["id"], {"view": view})
    else:
        connection.send_error(msg["id"], "not_found", "View not found")


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "geekmagic/views/create",
        vol.Required("name"): str,
        vol.Optional("layout", default=LAYOUT_GRID_2X2): str,
        vol.Optional("theme", default=THEME_WATCHOS): str,
        vol.Optional("widgets", default=[]): list,
        vol.Optional("custom_slots"): vol.Any(list, None),
    }
)
@websocket_api.async_response
async def ws_views_create(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Create a new view."""
    if (store := _require_store(hass, connection, msg)) is None:
        return
    custom_slots, errors = validate_view_fields(
        layout=msg["layout"],
        theme=msg["theme"],
        custom_slots=msg.get("custom_slots"),
    )
    if errors:
        connection.send_error(msg["id"], "invalid_format", "; ".join(errors))
        return
    view_id = await store.async_create_view(
        name=msg["name"],
        layout=msg["layout"],
        theme=msg["theme"],
        widgets=msg["widgets"],
        custom_slots=custom_slots,
    )
    connection.send_result(
        msg["id"],
        {
            "view_id": view_id,
            "view": store.get_view(view_id),
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "geekmagic/views/update",
        vol.Required("view_id"): str,
        vol.Optional("name"): str,
        vol.Optional("layout"): str,
        vol.Optional("theme"): str,
        vol.Optional("widgets"): list,
        vol.Optional("custom_slots"): vol.Any(list, None),
    }
)
@websocket_api.async_response
async def ws_views_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update a view configuration."""
    if (store := _require_store(hass, connection, msg)) is None:
        return
    view_id = msg["view_id"]

    existing = store.get_view(view_id)
    if not existing:
        connection.send_error(msg["id"], "not_found", "View not found")
        return

    # Build update dict from optional fields
    updates: dict[str, Any] = {
        key: msg[key] for key in ("name", "layout", "theme", "widgets") if key in msg
    }
    # The layout the view ends up with decides: this update's, else the
    # stored one's. Rects only mean something to the custom layout.
    effective_layout = updates.get("layout") or existing.get("layout", LAYOUT_GRID_2X2)
    cleaned_slots, errors = validate_view_fields(
        layout=updates.get("layout"),
        theme=updates.get("theme"),
        custom_slots=msg.get("custom_slots") if "custom_slots" in msg else None,
        effective_layout=effective_layout,
    )
    if errors:
        connection.send_error(msg["id"], "invalid_format", "; ".join(errors))
        return
    if "custom_slots" in msg:
        updates["custom_slots"] = cleaned_slots

    await store.async_update_view(view_id, **updates)

    # Notify all coordinators that use this view to refresh
    await notify_coordinators_of_view_change(hass, view_id)

    connection.send_result(msg["id"], {"view": store.get_view(view_id)})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "geekmagic/views/delete",
        vol.Required("view_id"): str,
    }
)
@websocket_api.async_response
async def ws_views_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete a view."""
    if (store := _require_store(hass, connection, msg)) is None:
        return
    view_id = msg["view_id"]

    if not store.get_view(view_id):
        connection.send_error(msg["id"], "not_found", "View not found")
        return

    await store.async_delete_view(view_id)

    # Remove from every display's assignments, loaded or not: a display
    # that is offline now would otherwise come back pointing at it.
    for entry in hass.config_entries.async_entries(DOMAIN):
        assigned = entry.options.get("assigned_views", [])
        if view_id in assigned:
            new_options = with_assigned_views(entry.options, [v for v in assigned if v != view_id])
            hass.config_entries.async_update_entry(entry, options=new_options)

    connection.send_result(msg["id"], {"success": True})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "geekmagic/views/duplicate",
        vol.Required("view_id"): str,
        vol.Optional("name"): str,
    }
)
@websocket_api.async_response
async def ws_views_duplicate(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Duplicate a view."""
    if (store := _require_store(hass, connection, msg)) is None:
        return
    new_id = await store.async_duplicate_view(msg["view_id"], msg.get("name"))

    if new_id:
        connection.send_result(
            msg["id"],
            {
                "view_id": new_id,
                "view": store.get_view(new_id),
            },
        )
    else:
        connection.send_error(msg["id"], "not_found", "Source view not found")


# =============================================================================
# Device Commands
# =============================================================================


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "geekmagic/devices/list"})
@callback
def ws_devices_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Get every GeekMagic display with its assignments.

    Every config entry is listed, loaded or not: a display Home Assistant
    can't reach (``setup_retry``) is still configured and its assigned views
    still live in the entry's options. Fields only a running coordinator
    knows (brightness, what is on screen, entities) are null or empty for
    an entry that isn't loaded; ``state`` and ``reason`` say why.
    """
    devices = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        coordinator = get_coordinator(hass, entry.entry_id)
        devices.append(
            _loaded_device(hass, entry, coordinator)
            if coordinator
            else _unloaded_device(hass, entry)
        )
    connection.send_result(msg["id"], {"devices": devices})


def _device_registry_id(hass: HomeAssistant, entry_id: str) -> str | None:
    """Return the Home Assistant device registry ID for a config entry, if any."""
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry_id)
    return devices[0].id if devices else None


def _entry_fields(
    hass: HomeAssistant, entry: ConfigEntry, options: Mapping[str, Any]
) -> dict[str, Any]:
    """What the panel needs that the config entry alone knows."""
    return {
        "entry_id": entry.entry_id,
        "device_id": _device_registry_id(hass, entry.entry_id),
        "assigned_views": options.get("assigned_views", []),
        "skipped_views": options.get(CONF_SKIPPED_VIEWS, []),
        "view_overrides": normalize_view_overrides(options.get(CONF_VIEW_OVERRIDES)),
        "refresh_interval": options.get(CONF_REFRESH_INTERVAL, DEFAULT_REFRESH_INTERVAL),
        "cycle_interval": options.get(CONF_SCREEN_CYCLE_INTERVAL, DEFAULT_SCREEN_CYCLE_INTERVAL),
        "state": entry.state.value,
        "reason": entry.reason,
        "disabled": entry.disabled_by is not None,
    }


def _loaded_device(
    hass: HomeAssistant, entry: ConfigEntry, coordinator: GeekMagicCoordinator
) -> dict[str, Any]:
    return {
        **_entry_fields(hass, entry, coordinator.options),
        "name": coordinator.device_name,
        "host": coordinator.device.host,
        "current_view_index": coordinator.current_screen,
        # The brightness the device reports, as the number entity shows it:
        # an option value is only the last one the panel wrote, and stays at
        # its default when brightness changed anywhere else.
        "brightness": coordinator.device_brightness_percent,
        "online": coordinator.last_update_success,
        "display_mode": coordinator.display_mode,
        "current_view_id": coordinator.current_view_id,
        "device_cycle_interval": coordinator.device_cycle_interval,
        "builtin_mode": _builtin_mode_name(coordinator),
        "entities": _device_entities(hass, coordinator),
    }


def _unloaded_device(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    return {
        **_entry_fields(hass, entry, entry.options),
        "name": entry.title,
        "host": entry.data.get(CONF_HOST, ""),
        "current_view_index": None,
        "brightness": None,
        "online": False,
        "display_mode": None,
        "current_view_id": None,
        "device_cycle_interval": 0,
        "builtin_mode": None,
        "entities": {},
    }


# Entities the panel drives directly, by unique-id suffix. Resolved through
# the registry because users can rename entity ids.
_PANEL_ENTITIES = {
    "display": ("select", "display"),
    "brightness": ("number", "brightness"),
    "cycle_interval": ("number", "cycle_interval"),
    "view_cycling": ("switch", "view_cycling"),
    "active": ("switch", "active"),
    "status": ("sensor", "status"),
    # Read only: the editor says when a device would show an animated view
    # as a still.
    "animations": ("switch", "animations"),
}


def _device_entities(hass: HomeAssistant, coordinator: GeekMagicCoordinator) -> dict[str, str]:
    """Current entity ids of a device's panel controls (missing ones omitted)."""
    entry = coordinator.config_entry
    if entry is None:
        return {}
    registry = er.async_get(hass)
    found: dict[str, str] = {}
    for key, (domain, suffix) in _PANEL_ENTITIES.items():
        entity_id = registry.async_get_entity_id(domain, DOMAIN, f"{entry.entry_id}_{suffix}")
        if entity_id:
            found[key] = entity_id
    preview = registry.async_get_entity_id("image", DOMAIN, f"{entry.entry_id}_preview")
    if preview:
        found["preview"] = preview
    return found


def _builtin_mode_name(coordinator: GeekMagicCoordinator) -> str | None:
    """Name of the firmware built-in mode on screen, if any."""
    if coordinator.display_mode != "builtin":
        return None
    for name, theme in coordinator.device.builtin_modes.items():
        if theme == coordinator.builtin_theme:
            return name
    return None


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "geekmagic/devices/show_view",
        vol.Required("entry_id"): str,
        vol.Required("view_id"): str,
    }
)
@websocket_api.async_response
async def ws_devices_show_view(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Show one of a device's assigned views now, by id."""
    coordinator = _live_coordinator_or_error(hass, connection, msg)
    if not coordinator:
        return
    try:
        await coordinator.async_show_view(msg["view_id"])
    except ValueError as err:
        connection.send_error(msg["id"], "not_assigned", str(err))
        return
    connection.send_result(msg["id"], {"current_view_id": coordinator.current_view_id})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "geekmagic/devices/assign_views",
        vol.Required("entry_id"): str,
        vol.Required("view_ids"): [str],
    }
)
@websocket_api.async_response
async def ws_devices_assign_views(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Assign views to a device.

    Works whether or not the display is loaded: the assignment is an entry
    option. A loaded display applies it at once (the options listener); one
    Home Assistant can't reach yet starts with it when its setup succeeds.
    """
    entry = _entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Device not found")
        return
    if (store := _require_store(hass, connection, msg)) is None:
        return

    existing_assigned = set(entry.options.get("assigned_views", []))
    view_ids = list(dict.fromkeys(msg["view_ids"]))
    missing = [
        view_id
        for view_id in view_ids
        if store.get_view(view_id) is None and view_id not in existing_assigned
    ]
    if missing:
        connection.send_error(
            msg["id"],
            "not_found",
            f"Unknown view ID(s): {', '.join(missing)}",
        )
        return
    # Silently prune any previously stored dangling IDs so the panel isn't locked out.
    view_ids = [view_id for view_id in view_ids if store.get_view(view_id) is not None]

    new_options = with_assigned_views(entry.options, view_ids)

    hass.config_entries.async_update_entry(entry, options=new_options)

    connection.send_result(msg["id"], {"success": True})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "geekmagic/devices/set_view_cycling",
        vol.Required("entry_id"): str,
        vol.Required("view_id"): str,
        vol.Required("cycle"): bool,
    }
)
@callback
def ws_devices_set_view_cycling(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Include an assigned view in View Cycling, or skip it.

    The panel's side of ``geekmagic.set_view_cycling``: an entry option,
    so it works whether or not the display is loaded.
    """
    entry = _entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Device not found")
        return
    if msg["view_id"] not in entry.options.get("assigned_views", []):
        connection.send_error(msg["id"], "not_assigned", "The view is not on this display")
        return
    set_views_cycling(hass, entry, [msg["view_id"]], msg["cycle"])
    connection.send_result(msg["id"], {"skipped_views": entry.options.get(CONF_SKIPPED_VIEWS, [])})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "geekmagic/devices/set_view_overrides",
        vol.Required("entry_id"): str,
        vol.Required("view_id"): str,
        vol.Required("overrides"): dict,
    }
)
@callback
def ws_devices_set_view_overrides(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Set per-display slot overrides (entity_id / label) for one assigned view."""
    entry = _entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Device not found")
        return
    if msg["view_id"] not in entry.options.get("assigned_views", []):
        connection.send_error(msg["id"], "not_assigned", "The view is not on this display")
        return
    overrides = set_view_overrides(hass, entry, msg["view_id"], msg["overrides"])
    connection.send_result(msg["id"], {"view_overrides": overrides})


# =============================================================================
# Preview Command
# =============================================================================


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "geekmagic/preview/render",
        vol.Required("view_config"): dict,
        vol.Optional("animate", default=False): bool,
        # What is wrong with each cell (``problems``): the editor's preview
        # asks; thumbnails, theme tiles and animations don't
        vol.Optional("problems", default=False): bool,
        # Optional display entry_id and per-slot overrides, so previews can
        # show how a shared view renders on a specific display
        vol.Optional("entry_id"): str,
        vol.Optional("overrides"): dict,
    }
)
@websocket_api.async_response
async def ws_preview_render(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Render a preview of a (possibly unsaved) view configuration.

    The view goes through the device's own frame pipeline (``frame``):
    the same layout builder, the same inputs (camera snapshots, album art,
    pictures, history, forecasts, templates) and the same render, so the
    preview is the frame a device showing this view is sent. Only the
    encoding differs: a PNG, never rotated.

    ``animatable`` says whether the view has animated widgets. With
    ``animate`` set, such a view comes back as the GIF an unrotated device
    with its Animations switch on is sent (``view.render_animated``), or
    as its first frame when that device would get a still instead: over
    the upload budget (``too_large``, with ``gif_bytes`` and
    ``max_bytes``) or a failed frame. ``animated`` says which one this
    image is. A rotated device is sent the same frames turned, whose GIF
    can differ in size.

    With ``problems`` set, a still also comes with ``problems``: by slot,
    what the AI tools report for the view (``problems.py``: before
    rendering, then what the render found, cellcheck included), each with
    its ``kind``, that kind's fields and the agents' ``message``. Checking
    never changes the image; a check that fails costs its problems, never
    the preview.
    """
    try:
        effective_view = apply_view_overrides(msg["view_config"], msg.get("overrides"))
        display_entry = _entry(hass, msg["entry_id"]) if msg.get("entry_id") else None
        rendered = await async_render_view(
            hass,
            effective_view,
            animate=msg["animate"],
            problems=msg["problems"],
            display_entry=display_entry,
            image_timeout=PREVIEW_IMAGE_TIMEOUT,
        )
        result: dict[str, Any] = {
            "image": base64.b64encode(rendered.image_bytes).decode("utf-8"),
            "content_type": rendered.content_type,
            "width": rendered.width,
            "height": rendered.height,
            # Pixel rects [x1, y1, x2, y2] of each slot, for the panel's
            # click-to-select overlay (theme-dependent padding and gap).
            "slots": rendered.slots,
            "animatable": rendered.animatable,
            "animated": rendered.animated,
            "too_large": rendered.too_large,
            "gif_bytes": rendered.gif_bytes,
            "max_bytes": rendered.max_bytes,
        }
        if rendered.problems is not None:
            known = _known_problems(hass, effective_view, len(rendered.slots))
            result["problems"] = [
                problem.as_dict(slot)
                for slot, problems in merge(known, rendered.problems).items()
                for problem in problems
            ]
        connection.send_result(msg["id"], result)
    except Exception as err:
        _LOGGER.exception("Error rendering preview")
        connection.send_error(msg["id"], "render_error", str(err))


def _known_problems(
    hass: HomeAssistant, view_config: dict[str, Any], slot_count: int
) -> dict[int, list[Problem]]:
    """``problems.view_problems`` against the live states, or nothing if it fails."""
    try:
        return view_problems(view_config, slot_count, hass.states.get)
    except Exception:
        _LOGGER.debug("Checking the preview's widgets failed", exc_info=True)
        return {}


# =============================================================================
# Helper Functions
# =============================================================================


def _entry(hass: HomeAssistant, entry_id: str) -> ConfigEntry | None:
    """This integration's config entry ``entry_id``, loaded or not."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        return None
    return entry


def _live_coordinator_or_error(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> GeekMagicCoordinator | None:
    """The running coordinator of ``msg["entry_id"]``, or send why there is none.

    ``not_loaded`` for a configured display Home Assistant hasn't set up
    (unreachable, disabled, failed), ``not_found`` for an unknown entry.
    """
    coordinator = get_coordinator(hass, msg["entry_id"])
    if coordinator:
        return coordinator
    entry = _entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Device not found")
        return None
    detail = f": {entry.reason}" if entry.reason else ""
    connection.send_error(
        msg["id"],
        "not_loaded",
        f"{entry.title} isn't connected ({entry.state.value}{detail}). "
        "Home Assistant sets it up again once it can reach the display.",
    )
    return None
