"""GeekMagic view editing as LLM tools.

Tools an AI agent uses to build and edit views, the same thing the panel
does. They are part of Home Assistant's built-in "Home Assistant" LLM API
(2026.11+), which manages Home Assistant itself and is admin-only: the
``llm`` platform (``llm.py``) adds them to it. MCP clients (Claude,
ChatGPT... through Home Assistant's MCP Server integration) and Assist
with an LLM conversation agent get them from there.

The tools go through the same store and coordinators as the panel's
websocket commands, and are admin-only like them. Each declares MCP hints
(read-only, destructive...): the MCP Server's read-only mode (2026.12+)
keeps the ones that change nothing.

Writes are validated against the widget ``SCHEMA``s before they are
saved, and every error says what was wrong and what is accepted, so a
model can correct itself instead of saving a view that renders blank.

Models cannot see the screen through either channel (tool results are
text), so ``geekmagic__render_view`` returns a short-lived link to the
rendered PNG (for clients that can fetch it) and a per-slot report of
what each cell shows and what is wrong with it (for those that can't).
"""

from __future__ import annotations

import asyncio
import copy
import logging
import math
import re
import secrets
import time
from dataclasses import dataclass
from datetime import timedelta
from io import BytesIO
from typing import TYPE_CHECKING, Any, ClassVar

import voluptuous as vol
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State, callback, valid_entity_id
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import llm
from homeassistant.helpers.http import KEY_HASS
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey
from PIL import Image as PILImage

from .animation import frame_timing
from .cellcheck import cell_warnings
from .const import (
    CONF_ENABLE_ANIMATIONS,
    CONF_SCREEN_CYCLE_INTERVAL,
    DEFAULT_ENABLE_ANIMATIONS,
    DEFAULT_SCREEN_CYCLE_INTERVAL,
    DOMAIN,
    LAYOUT_FULLSCREEN,
    LAYOUT_GRID_2X2,
    LAYOUT_NAMES,
    LAYOUT_SLOT_COUNTS,
    MAX_IMAGE_SIZE,
    THEME_OPTIONS,
    THEME_WATCHOS,
)
from .engine_probe import async_engine_ready
from .frame import FrameInputs
from .history import Series
from .htmldoc import CellContext
from .renderer import Renderer
from .view import (
    assemble_widget_states,
    build_layout,
    layout_widgets,
    render_animated,
    render_still,
)
from .websocket import (
    PREVIEW_IMAGE_TIMEOUT,
    _get_coordinator,
    _notify_coordinators_of_view_change,
)
from .widgets import WIDGET_CLASSES, WIDGET_TYPE_SCHEMAS, build_widget, stored_slot
from .widgets.base import BrokenWidget
from .widgets.chart import ChartWidget
from .widgets.html import (
    TEMPLATE_REFERENCE,
    HtmlWidget,
    template_error,
    template_problems,
    template_syntax_error,
)
from .widgets.state import WidgetState

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.config_entries import ConfigEntry

    from .store import GeekMagicStore
    from .widgets.base import Widget

_LOGGER = logging.getLogger(__name__)

# Rendered images (stills, an animation's frames, its GIF), by unguessable
# file name ("<token>.png"), until they expire.
DATA_RENDERS: HassKey[dict[str, tuple[float, bytes]]] = HassKey(f"{DOMAIN}_llm_renders")
DATA_RENDER_VIEW: HassKey[bool] = HassKey(f"{DOMAIN}_llm_render_view")
RENDER_URL = "/api/geekmagic/render/{name}"
RENDER_TTL = timedelta(minutes=10)
MAX_RENDERS = 30
_RENDER_TYPES = {"png": "image/png", "gif": "image/gif"}
# An animated view's loop, as one still an agent can look at: this many
# frames spread over the loop, in a grid this many wide
_SHEET_FRAMES = 8
_SHEET_COLUMNS = 4  # 5 past 8 frames
_SHEET_GAP_PX = 4

_HEX_COLOR = re.compile(r"^#?([0-9a-fA-F]{6})$")
# geekmagic__eval_template: pictures elided, output capped
_DATA_URI = re.compile(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+")
MAX_TEMPLATE_OUTPUT = 4000

API_PROMPT = """\
GeekMagic displays: the geekmagic__ tools build and edit what they show.
- A display is a 240x240 px screen, about 3 cm wide, read from up to a metre \
away. It shows one view at a time and cycles through the views assigned to it.
- A view has a layout (how the screen is split into slots, numbered from 0), \
a theme, and one widget per slot. Fewer, bigger cells read better: prefer 2-4 \
slots. A widget's label is optional; leave it out unless the entity name is \
unclear.
- Start with geekmagic__get_catalog (layouts, themes, widget types and their \
options) and geekmagic__get_views (a compact list: pass view to read one in \
full). Find entity ids with geekmagic__find_entities; never guess one.
- Build a view in one call: geekmagic__create_view with its widgets. Every \
write returns the render of what it saved: each slot's problems and \
image_url. Fix every problem, and if you can fetch URLs, look at the image.
- Change part of a widget with geekmagic__edit_widget: html_edits change a \
template in place, so never resend a whole template for a small change.
- Try before saving: geekmagic__render_view renders unsaved changes \
(set_widgets, edit_widgets, layout, theme) with stand-in states, forecasts \
and histories, to test long, negative, unavailable or missing values. Never save test \
values or debug output, and don't make scratch views to try things.
- An html widget draws your own HTML/CSS: read the catalog's template \
reference first; its templates are Jinja with their own data functions, not \
Home Assistant's templates. To see what data a template gets (history(), \
forecast(), attributes), run it with geekmagic__eval_template (with view \
and slot, in that cell).
- Animated html (options.animate): every render of it returns animation, \
with frames_url (frames across the loop in one image: look at it to see the \
motion) and whether the GIF fits the display's upload. A display plays it \
only with its Animations switch on (geekmagic__get_views says).
- Colour comes from the theme (watchos unless the user wants another). \
Without a colour a widget takes its slot's accent, which only decorates: set \
one only when the colour means something. The night theme ignores them.
- A display shows every change to a view assigned to it at once: try changes \
with render_view first. For a large rework of such a view, copy it with \
geekmagic__duplicate_view, edit the copy, then assign it in the original's \
place, unless the user asked to change it in place.
- A new view shows nowhere until it is assigned: geekmagic__assign_views with \
add appends it and show switches the display to it (views replaces the whole \
list).
- Delete only views you created in this conversation, or that the user asked \
you to delete (geekmagic__delete_view); a view a display has can't be deleted.
"""


# =============================================================================
# Registration
# =============================================================================


def core_has_home_assistant_api() -> bool:
    """Whether this core's built-in "Home Assistant" API takes integration tools."""
    return hasattr(llm, "LLM_API_HOME_ASSISTANT")


def make_tools() -> list[llm.Tool]:
    """A fresh instance of every GeekMagic tool."""
    return [tool() for tool in _TOOLS]


@callback
def async_setup_render_view(hass: HomeAssistant) -> None:
    """Serve ``geekmagic__render_view``'s images (once per process).

    At setup: aiohttp freezes its router once Home Assistant's web server
    runs, so it can't wait for the first render. Only where the tools are
    offered (``llm.py``).
    """
    if (
        core_has_home_assistant_api()
        and hass.http is not None
        and not hass.data.get(DATA_RENDER_VIEW)
    ):
        hass.http.register_view(RenderImageView())
        hass.data[DATA_RENDER_VIEW] = True


async def _is_admin(hass: HomeAssistant, llm_context: llm.LLMContext) -> bool:
    context = llm_context.context
    if context is None or not context.user_id:
        return False
    user = await hass.auth.async_get_user(context.user_id)
    return user is not None and user.is_admin


# =============================================================================
# Tool plumbing
# =============================================================================


def _result(data: dict[str, Any]) -> Any:
    """A ``ToolResult`` where the core has it; a bare dict is deprecated there."""
    cls = getattr(llm, "ToolResult", None)
    return cls(data=data) if cls is not None else data


class GeekMagicTool(llm.Tool):
    """Base for the GeekMagic tools: admin check, store access, result type."""

    integration = DOMAIN
    # MCP hints (``llm.ToolAnnotations``), over core's cautious defaults:
    # writes, may change or drop what is there (``destructive``, rather
    # than only adding), and repeating a call may do more. None of the
    # tools reach outside Home Assistant.
    hints: ClassVar[dict[str, bool]] = {}

    def __init__(self) -> None:
        """Set the MCP hints where the core supports them."""
        if (annotations := getattr(llm, "ToolAnnotations", None)) is not None:
            self.annotations = annotations(**{"open_world": False} | self.hints)

    async def async_call(
        self, hass: HomeAssistant, tool_input: llm.ToolInput, llm_context: llm.LLMContext
    ) -> Any:
        """Check the caller is an admin, then run the tool."""
        if not await _is_admin(hass, llm_context):
            raise HomeAssistantError("GeekMagic tools need a Home Assistant administrator")
        return _result(await self._async_run(hass, tool_input.tool_args))

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class _ReadOnlyTool(GeekMagicTool):
    hints: ClassVar[dict[str, bool]] = {"read_only": True, "destructive": False, "idempotent": True}


def _store(hass: HomeAssistant) -> GeekMagicStore:
    return hass.data[DOMAIN]["store"]


def _find_view(hass: HomeAssistant, ref: str) -> dict[str, Any]:
    """A view by id, or by name when no id matches (case-insensitive)."""
    store = _store(hass)
    if view := store.get_view(ref):
        return view
    matches = [v for v in store.views.values() if v.get("name", "").lower() == ref.lower()]
    if len(matches) == 1:
        return matches[0]
    if matches:
        ids = ", ".join(
            f"{v['id']} ({v.get('layout')}, widgets: {len(v.get('widgets', []))})" for v in matches
        )
        raise HomeAssistantError(f'Several views are named "{ref}"; use an id: {ids}')
    known = ", ".join(f"{v['id']} ({v.get('name')})" for v in store.get_views_list()) or "none"
    raise HomeAssistantError(f'No view "{ref}". Views: {known}')


def _find_display(hass: HomeAssistant, ref: str) -> ConfigEntry:
    """A display's config entry by entry id, or by name (case-insensitive)."""
    entries = hass.config_entries.async_entries(DOMAIN)
    for entry in entries:
        if entry.entry_id == ref:
            return entry
    matches = [e for e in entries if _display_name(hass, e).lower() == ref.lower()]
    if len(matches) == 1:
        return matches[0]
    known = ", ".join(f"{e.entry_id} ({_display_name(hass, e)})" for e in entries) or "none"
    raise HomeAssistantError(f'No single display "{ref}". Displays: {known}')


def _display_name(hass: HomeAssistant, entry: ConfigEntry) -> str:
    coordinator = _get_coordinator(hass, entry.entry_id)
    return coordinator.device_name if coordinator else entry.title


def _area_names(hass: HomeAssistant) -> Callable[[str], str | None]:
    """An entity's area name: its own area, else its device's."""
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    areas = ar.async_get(hass)

    def area_of(entity_id: str) -> str | None:
        entry = entities.async_get(entity_id)
        if entry is None:
            return None
        area_id = entry.area_id
        if area_id is None and entry.device_id and (device := devices.async_get(entry.device_id)):
            area_id = device.area_id
        area = areas.async_get_area(area_id) if area_id else None
        return area.name if area else None

    return area_of


def _layout_slots(layout_id: str) -> list[list[int]]:
    """Each slot's ``[x, y, w, h]`` on the 240x240 screen, in px from the top-left corner."""
    layout = build_layout({"layout": layout_id, "widgets": [{"type": "text"}]})
    return [[x1, y1, x2 - x1, y2 - y1] for x1, y1, x2, y2 in (slot.rect for slot in layout.slots)]


async def _async_save_view(hass: HomeAssistant, view_id: str, **updates: Any) -> None:
    await _store(hass).async_update_view(view_id, **updates)
    await _notify_coordinators_of_view_change(hass, view_id)


# =============================================================================
# Validation
# =============================================================================


def _rgb(value: Any, where: str, errors: list[str]) -> list[int] | None:
    """``[r, g, b]`` from a list or a ``#rrggbb`` string."""
    if isinstance(value, str) and (match := _HEX_COLOR.match(value.strip())):
        raw = match.group(1)
        return [int(raw[i : i + 2], 16) for i in (0, 2, 4)]
    if (
        isinstance(value, list | tuple)
        and len(value) == 3
        and all(isinstance(c, int) and not isinstance(c, bool) and 0 <= c <= 255 for c in value)
    ):
        return list(value)
    errors.append(f'{where}: a colour is "#rrggbb" or [r, g, b] (0-255), got {value!r}')
    return None


def _is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _check_entity(
    hass: HomeAssistant,
    entity_id: Any,
    where: str,
    errors: list[str],
    domains: list[str] | None = None,
) -> None:
    if not isinstance(entity_id, str) or not entity_id:
        errors.append(f"{where}: an entity id is required")
        return
    if hass.states.get(entity_id) is None:
        errors.append(
            f"{where}: entity {entity_id} does not exist (find ids with geekmagic__find_entities)"
        )
        return
    if domains and entity_id.split(".", 1)[0] not in domains:
        errors.append(f"{where}: {entity_id} must be one of the domains {', '.join(domains)}")


_ITEM_FIELDS: dict[str, dict[str, str]] = {
    # Fields of each row of the list-valued option types.
    "thresholds": {"value": "number", "color": "color"},
    "progress_items": {
        "entity_id": "entity",
        "label": "text",
        "target": "number",
        "color": "color",
        "icon": "icon",
        "unit": "text",
    },
    "status_entities": {"entity_id": "entity", "label": "text", "icon": "icon"},
}


def _check_value(
    hass: HomeAssistant, spec_type: str, value: Any, where: str, errors: list[str]
) -> Any:
    """``value`` checked (and normalised) as an option of type ``spec_type``."""
    if spec_type == "boolean":
        if not isinstance(value, bool):
            errors.append(f"{where}: expected true or false, got {value!r}")
    elif spec_type == "number":
        if not _is_number(value):
            errors.append(f"{where}: expected a number, got {value!r}")
    elif spec_type == "color":
        return _rgb(value, where, errors)
    elif spec_type == "icon":
        if not isinstance(value, str) or not value.startswith("mdi:"):
            errors.append(f'{where}: expected a Material Design icon like "mdi:lightbulb"')
    elif spec_type == "entity":
        _check_entity(hass, value, where, errors)
    elif spec_type in _ITEM_FIELDS:
        return _check_rows(hass, spec_type, value, where, errors)
    elif not isinstance(value, str):  # text, textarea, timezone, select (checked by caller)
        errors.append(f"{where}: expected a string, got {value!r}")
    return value


def _check_rows(
    hass: HomeAssistant, spec_type: str, value: Any, where: str, errors: list[str]
) -> Any:
    fields = _ITEM_FIELDS[spec_type]
    if not isinstance(value, list):
        errors.append(f"{where}: expected a list of objects with {', '.join(fields)}")
        return value
    rows = []
    for index, row in enumerate(value):
        here = f"{where}[{index}]"
        if not isinstance(row, dict):
            errors.append(f"{here}: expected an object with {', '.join(fields)}")
            continue
        if "entity_id" in fields and row.get("entity_id") == "":
            continue  # the panel's blank "Add" row: nothing to show
        clean = {}
        for key, item in row.items():
            if key not in fields:
                errors.append(f"{here}: unknown field {key!r} (fields: {', '.join(fields)})")
                continue
            clean[key] = _check_value(hass, fields[key], item, f"{here}.{key}", errors)
        required = "entity_id" if "entity_id" in fields else "value"
        if required not in row:
            errors.append(f"{here}: {required} is required")
        rows.append(clean)
    return rows


def _entity_in_options(widget_type: Any) -> bool:
    """Whether a widget type keeps its entity in ``options.entity_id``.

    The html and text widgets have no widget-level entity picker in the
    panel (``needs_entity`` is off) but an Entity option, which wins over
    a widget-level ``entity_id``. Agents get one field for both:
    ``entity_id``, stored where the panel edits it.
    """
    schema = WIDGET_TYPE_SCHEMAS.get(widget_type) or {}
    return any(spec["key"] == "entity_id" for spec in schema.get("options", []))


def widget_entity(config: dict[str, Any]) -> str | None:
    """The entity a stored widget shows (its Entity option, for html and text)."""
    options = config.get("options")
    if (
        _entity_in_options(config.get("type"))
        and isinstance(options, dict)
        and (entity_id := options.get("entity_id"))
    ):
        return entity_id
    return config.get("entity_id")


def _check_option(
    hass: HomeAssistant, spec: dict[str, Any], raw: Any, where: str, errors: list[str]
) -> Any:
    """``raw`` checked (and normalised) as the value of the option ``spec``."""
    value = _check_value(hass, spec["type"], raw, where, errors)
    if spec["type"] == "select" and value not in spec.get("options", []):
        errors.append(f"{where}: one of {spec.get('options')}, got {value!r}")
    if (
        spec["type"] == "number"
        and _is_number(value)
        and (value < spec.get("min", value) or value > spec.get("max", value))
    ):
        errors.append(f"{where}: between {spec.get('min')} and {spec.get('max')}")
    return value


def _widget_from_args(
    hass: HomeAssistant, view: dict[str, Any], args: dict[str, Any], errors: list[str], where: str
) -> dict[str, Any] | None:
    """The widget ``args`` describe, as the panel stores it; its problems go to ``errors``.

    ``where`` prefixes each problem (``widgets[2].``) when several widgets
    are checked at once.
    """
    widget_type = args.get("type")
    schema = WIDGET_TYPE_SCHEMAS.get(widget_type) if isinstance(widget_type, str) else None
    if widget_type not in WIDGET_CLASSES or schema is None:
        errors.append(
            f"{where}type: unknown widget type {widget_type!r}. "
            f"Types: {', '.join(WIDGET_TYPE_SCHEMAS)}"
        )
        return None
    slot = args.get("slot")
    layout_id = view.get("layout", LAYOUT_GRID_2X2)
    slots = LAYOUT_SLOT_COUNTS.get(layout_id, 4)
    if not isinstance(slot, int) or isinstance(slot, bool) or not 0 <= slot < slots:
        errors.append(f"{where}slot: layout {layout_id} has slots 0 to {slots - 1}")

    widget: dict[str, Any] = {"type": widget_type, "slot": slot}
    raw_options = dict(args.get("options") or {})
    entity_id = args.get("entity_id")
    in_options = _entity_in_options(widget_type)
    if in_options and (option_entity := raw_options.pop("entity_id", None)):
        if entity_id and entity_id != option_entity:
            errors.append(
                f"{where}entity_id: {entity_id} and options.entity_id {option_entity} differ: "
                "give the entity once, as entity_id"
            )
        entity_id = entity_id or option_entity
    if entity_id:
        domains = None if in_options else schema.get("entity_domains")
        _check_entity(hass, entity_id, f"{where}entity_id", errors, domains)
        if not in_options:
            widget["entity_id"] = entity_id
    elif schema.get("needs_entity"):
        errors.append(f"{where}entity_id: a {widget_type} widget needs an entity")
    if label := args.get("label"):
        widget["label"] = label
    if (color := args.get("color")) is not None:
        widget["color"] = _rgb(color, f"{where}color", errors)

    specs = {spec["key"]: spec for spec in schema.get("options", [])}
    options: dict[str, Any] = {}
    for key, raw in raw_options.items():
        if (spec := specs.get(key)) is None:
            errors.append(
                f"{where}options.{key}: not an option of {widget_type} "
                f"(options: {', '.join(specs) or 'none'})"
            )
            continue
        options[key] = _check_option(hass, spec, raw, f"{where}options.{key}", errors)
    if entity_id and in_options:
        options["entity_id"] = entity_id
    if options:
        widget["options"] = options
    if (
        widget_type == "html"
        and isinstance(source := options.get("html"), str)
        and (syntax := template_syntax_error(source))
    ):
        errors.append(f"{where}options.html: {syntax}")
    return widget


def validate_widget(
    hass: HomeAssistant, view: dict[str, Any], slot: int, args: dict[str, Any]
) -> dict[str, Any]:
    """The widget ``args`` describe, as the panel stores it, or raise every problem."""
    errors: list[str] = []
    widget = _widget_from_args(hass, view, {**args, "slot": slot}, errors, "")
    if errors or widget is None:
        raise HomeAssistantError("Widget not saved:\n- " + "\n- ".join(errors))
    return widget


def _layout_theme_errors(layout: Any, theme: Any, where: str = "") -> list[str]:
    errors = []
    if layout is not None and layout not in LAYOUT_SLOT_COUNTS:
        errors.append(f"{where}layout: one of {', '.join(LAYOUT_SLOT_COUNTS)}")
    if theme is not None and theme not in THEME_OPTIONS:
        errors.append(f"{where}theme: one of {', '.join(THEME_OPTIONS)}")
    return errors


def _raise(errors: list[str], what: str = "Not saved") -> None:
    if errors:
        raise HomeAssistantError(f"{what}:\n- " + "\n- ".join(errors))


def _slot_widget(view: dict[str, Any], slot: Any) -> dict[str, Any] | None:
    return next((w for w in view.get("widgets", []) if stored_slot(w) == slot), None)


def _with_widget(view: dict[str, Any], widget: dict[str, Any]) -> list[dict[str, Any]]:
    """``view``'s widgets with ``widget`` in its slot, replacing what was there."""
    widgets = [w for w in view.get("widgets", []) if stored_slot(w) != widget["slot"]]
    widgets.append(widget)
    widgets.sort(key=lambda w: stored_slot(w) or 0)
    return widgets


_MISSING = object()


def _patched_widget(
    hass: HomeAssistant, view: dict[str, Any], args: dict[str, Any], errors: list[str], where: str
) -> dict[str, Any] | None:
    """The widget in ``args["slot"]`` with ``args``' changes; problems go to ``errors``.

    ``options`` merge into the stored ones (None removes one); entity_id,
    label and color replace ("" or None removes them); each html edit
    replaces text that occurs exactly once in the template, in order.
    Only what changes is validated, so stored options the panel saved
    long ago pass through untouched.
    """
    slot = args.get("slot")
    current = _slot_widget(view, slot)
    if current is None:
        errors.append(
            f"{where}slot: slot {slot} is empty: put a widget there with geekmagic__set_widget"
        )
        return None
    widget_type = current.get("type")
    schema = WIDGET_TYPE_SCHEMAS.get(widget_type) or {}
    specs = {spec["key"]: spec for spec in schema.get("options", [])}
    widget = copy.deepcopy(current)
    stored_options = widget.get("options")
    options = dict(stored_options) if isinstance(stored_options, dict) else {}
    patch = dict(args.get("options") or {})
    in_options = _entity_in_options(widget_type)

    entity: Any = args.get("entity_id", _MISSING)
    if in_options and "entity_id" in patch:
        option_entity = patch.pop("entity_id")
        if entity is not _MISSING and entity != option_entity:
            errors.append(
                f"{where}entity_id: {entity} and options.entity_id {option_entity} differ: "
                "give the entity once, as entity_id"
            )
        entity = option_entity
    if entity is not _MISSING:
        holder = options if in_options else widget
        if entity in (None, ""):
            holder.pop("entity_id", None)
            if schema.get("needs_entity"):
                errors.append(f"{where}entity_id: a {widget_type} widget needs an entity")
        else:
            domains = None if in_options else schema.get("entity_domains")
            _check_entity(hass, entity, f"{where}entity_id", errors, domains)
            holder["entity_id"] = entity
    if "label" in args:
        if args["label"] in (None, ""):
            widget.pop("label", None)
        else:
            widget["label"] = args["label"]
    if "color" in args:
        if args["color"] in (None, ""):
            widget.pop("color", None)
        else:
            widget["color"] = _rgb(args["color"], f"{where}color", errors)

    edits = args.get("html_edits") or []
    if edits and "html" in patch:
        errors.append(
            f"{where}html_edits: change the template either with options.html or with "
            "html_edits, not both"
        )
    for key, raw in patch.items():
        if (spec := specs.get(key)) is None:
            errors.append(
                f"{where}options.{key}: not an option of {widget_type} "
                f"(options: {', '.join(specs) or 'none'})"
            )
        elif raw is None:
            options.pop(key, None)
        else:
            options[key] = _check_option(hass, spec, raw, f"{where}options.{key}", errors)
    if edits:
        source = options.get("html")
        if widget_type != "html" or not isinstance(source, str):
            errors.append(f"{where}html_edits: slot {slot} has no html template to edit")
        else:
            options["html"] = _apply_html_edits(source, edits, errors, f"{where}html_edits")
    if options:
        widget["options"] = options
    else:
        widget.pop("options", None)
    if (
        widget_type == "html"
        and ("html" in patch or edits)
        and isinstance(options.get("html"), str)
        and (syntax := template_syntax_error(options["html"]))
    ):
        errors.append(f"{where}options.html: {syntax}")
    return widget


def _apply_html_edits(source: str, edits: list[Any], errors: list[str], where: str) -> str:
    """``source`` with each ``{old, new}`` applied in turn; stops at the first that can't be."""
    for index, edit in enumerate(edits):
        here = f"{where}[{index}]"
        old = edit.get("old") if isinstance(edit, dict) else None
        new = edit.get("new", "") if isinstance(edit, dict) else None
        if not isinstance(old, str) or not old or not isinstance(new, str):
            errors.append(
                f'{here}: expected {{"old": text in the template, "new": its replacement}}'
            )
            break
        if old == new:
            errors.append(f"{here}: old and new are the same: nothing would change")
            break
        if (count := source.count(old)) != 1:
            errors.append(
                f"{here}: old occurs {count} times in the template, it must occur exactly once "
                "(include more of the text around it)"
            )
            break
        source = source.replace(old, new)
    return source


# What an unavailable entity keeps of its attributes in Home Assistant: the
# ones about the entity, not its readings (a weather's temperature goes)
_UNAVAILABLE_ATTRIBUTES = {
    "friendly_name",
    "icon",
    "unit_of_measurement",
    "device_class",
    "state_class",
    "entity_picture",
    "supported_features",
    "attribution",
}


def _stand_in_states(hass: HomeAssistant, raw: Any, errors: list[str]) -> dict[str, State]:
    """Stand-in entity states, from ``{"sensor.x": "12.5" | {"state", "attributes"}}``.

    Attributes are merged over the entity's real ones (None removes one);
    without a state, the real state stays. An unavailable stand-in keeps
    only the real attributes Home Assistant keeps for one.
    """
    if not isinstance(raw, dict):
        errors.append(
            'states: expected {"sensor.x": "12.5"} or {"sensor.x": {"state", "attributes"}}'
        )
        return {}
    states: dict[str, State] = {}
    for entity_id, value in raw.items():
        where = f"states.{entity_id}"
        if not valid_entity_id(entity_id):
            errors.append(f"{where}: not an entity id")
            continue
        real = hass.states.get(entity_id)
        attributes: Any = {}
        state = value
        if isinstance(value, dict):
            attributes = value.get("attributes") or {}
            state = value.get("state", real.state if real else None)
        if not isinstance(attributes, dict):
            errors.append(f"{where}.attributes: expected an object")
            continue
        if isinstance(state, bool) or not isinstance(state, str | int | float):
            errors.append(f"{where}: a state is a string or a number, got {state!r}")
            continue
        kept = dict(real.attributes) if real else {}
        if str(state) == STATE_UNAVAILABLE:
            kept = {k: v for k, v in kept.items() if k in _UNAVAILABLE_ATTRIBUTES}
        merged = {k: v for k, v in {**kept, **attributes}.items() if v is not None}
        try:
            states[entity_id] = State(entity_id, str(state), merged)
        except HomeAssistantError as err:
            errors.append(f"{where}: {err}")
    return states


def _stand_in_forecasts(raw: Any, errors: list[str]) -> dict[str, list[dict[str, Any]]]:
    """Stand-in daily forecasts, from ``{"weather.x": [{...day...}, ...]}``."""
    shape = (
        'forecasts: expected {"weather.home": [{"datetime": "2026-12-03", "condition": '
        '"rainy", "temperature": 9, "templow": 2}, ...]}, today first'
    )
    if not isinstance(raw, dict):
        errors.append(shape)
        return {}
    forecasts = {}
    for entity_id, days in raw.items():
        if not str(entity_id).startswith("weather.") or not valid_entity_id(entity_id):
            errors.append(f"forecasts.{entity_id}: not a weather entity id")
        elif not isinstance(days, list) or not all(isinstance(day, dict) for day in days):
            errors.append(f"forecasts.{entity_id}: {shape}")
        else:
            forecasts[entity_id] = days
    return forecasts


_HISTORY_SHAPE = (
    'histories: expected {"sensor.x": [12.5, 13.1, ...]} (oldest first, spread over '
    'the window) or {"sensor.x": {"values": [...], "hours": 7}} for a history that only '
    "covers its last 7 hours; [] for none"
)


def _stand_in_histories(raw: Any, errors: list[str]) -> dict[str, tuple[list[float], float | None]]:
    """Stand-in histories: ``{"sensor.x": [values] | {"values", "hours"}}``.

    Each replaces what a chart or ``history()`` gets for that entity, over
    whatever window it asks for; ``hours`` (else the whole window) is the
    span the values cover.
    """
    if not isinstance(raw, dict):
        errors.append(_HISTORY_SHAPE)
        return {}
    histories: dict[str, tuple[list[float], float | None]] = {}
    for entity_id, given in raw.items():
        where = f"histories.{entity_id}"
        if not valid_entity_id(str(entity_id)):
            errors.append(f"{where}: not an entity id")
            continue
        values, hours = given, None
        if isinstance(given, dict):
            values, hours = given.get("values"), given.get("hours")
            if hours is not None and not (_is_number(hours) and 0 < hours <= 24):
                errors.append(f"{where}.hours: above 0, up to 24, got {hours!r}")
                continue
        if not isinstance(values, list) or not all(_is_number(v) for v in values):
            errors.append(f"{where}: {_HISTORY_SHAPE}")
            continue
        histories[entity_id] = ([float(v) for v in values], None if hours is None else float(hours))
    return histories


def _apply_histories(
    inputs: FrameInputs,
    widgets: list[Widget],
    histories: dict[str, tuple[list[float], float | None]],
) -> None:
    """Put stand-in histories where the widgets' series would be."""
    wanted: set[tuple[str, float]] = set()
    for widget in widgets:
        if isinstance(widget, ChartWidget) and widget.config.entity_id:
            wanted.add((widget.config.entity_id, widget.hours))
        elif isinstance(widget, HtmlWidget):
            wanted.update(widget.history_series)
    for entity_id, window in wanted:
        if entity_id not in histories:
            continue
        values, hours = histories[entity_id]
        if values:
            span = min(hours or window, window)
            inputs.chart_history[entity_id, window] = Series(
                values, hours=span, min=min(values), max=max(values)
            )
        else:
            inputs.chart_history.pop((entity_id, window), None)


def _state_getter(
    hass: HomeAssistant, stand_ins: dict[str, State]
) -> Callable[[str], State | None] | None:
    """``hass.states.get`` with ``stand_ins`` first; None without any."""
    if not stand_ins:
        return None

    def get_state(entity_id: str) -> State | None:
        return stand_ins.get(entity_id) or hass.states.get(entity_id)

    return get_state


@dataclass
class _Draft:
    """A view with unsaved changes, and what it is rendered with."""

    view: dict[str, Any]
    changes: list[str]
    get_state: Callable[[str], State | None] | None = None
    forecasts: dict[str, list[dict[str, Any]]] | None = None
    histories: dict[str, tuple[list[float], float | None]] | None = None

    def note(self) -> str | None:
        if not self.changes:
            return None
        note = "not saved: " + "; ".join(self.changes)
        if self.get_state is not None and _has_ha_templates(self.view):
            note += " (Home Assistant templates in labels and text widgets read the real states)"
        return note


def _has_ha_templates(view: dict[str, Any]) -> bool:
    """Whether a widget renders a Home Assistant template (a label, a text widget)."""
    for widget in view.get("widgets", []):
        parts = [widget.get("label")]
        if widget.get("type") != "html":
            parts.extend((widget.get("options") or {}).values())
        if any(isinstance(p, str) and ("{{" in p or "{%" in p) for p in parts):
            return True
    return False


def _draft(hass: HomeAssistant, view: dict[str, Any], args: dict[str, Any]) -> _Draft:
    """``view`` with the unsaved changes and stand-in values ``args`` give, or raise."""
    errors = _layout_theme_errors(args.get("layout"), args.get("theme"))
    draft = copy.deepcopy(view)
    changes: list[str] = []
    for key in ("layout", "theme"):
        if args.get(key) and not errors:
            draft[key] = args[key]
            changes.append(f"{key} {args[key]}")
    for slot in args.get("clear_slots") or []:
        draft["widgets"] = [w for w in draft.get("widgets", []) if stored_slot(w) != slot]
        changes.append(f"slot {slot} cleared")
    for index, item in enumerate(args.get("set_widgets") or []):
        where = f"set_widgets[{index}]."
        if not isinstance(item, dict):
            errors.append(f"{where[:-1]}: expected a widget, as geekmagic__set_widget takes it")
        elif (widget := _widget_from_args(hass, draft, item, errors, where)) is not None:
            draft["widgets"] = _with_widget(draft, widget)
            changes.append(f"slot {widget['slot']} set")
    for index, item in enumerate(args.get("edit_widgets") or []):
        where = f"edit_widgets[{index}]."
        if not isinstance(item, dict):
            errors.append(f"{where[:-1]}: expected an edit, as geekmagic__edit_widget takes it")
        elif (widget := _patched_widget(hass, draft, item, errors, where)) is not None:
            draft["widgets"] = _with_widget(draft, widget)
            changes.append(f"slot {widget['slot']} edited")
    stand_ins = _stand_in_states(hass, args["states"], errors) if "states" in args else {}
    forecasts = _stand_in_forecasts(args["forecasts"], errors) if "forecasts" in args else {}
    histories = _stand_in_histories(args["histories"], errors) if "histories" in args else {}
    if stand_ins:
        changes.append("stand-in states for " + ", ".join(stand_ins))
    if forecasts:
        changes.append("stand-in forecasts for " + ", ".join(forecasts))
    if histories:
        changes.append("stand-in history for " + ", ".join(histories))
    _raise(errors, "Not rendered")
    return _Draft(
        draft, changes, _state_getter(hass, stand_ins), forecasts or None, histories or None
    )


# =============================================================================
# The report a model reads instead of the screen
# =============================================================================

# Widgets that draw their entity's state as a number: on "off" they show no value
_NUMERIC_WIDGETS = frozenset({"gauge", "candlestick", "progress"})


def _as_number(value: Any) -> float | None:
    if _is_number(value):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def _is_numeric(state: State) -> bool:
    """Whether an entity reads as a number (or is one that does, unavailable now)."""
    if _as_number(state.state) is not None:
        return True
    return state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN) and bool(
        state.attributes.get("unit_of_measurement") or state.attributes.get("state_class")
    )


def _stored_option_problems(widget_type: str, options: Any) -> list[str]:
    """Stored options a widget can't use: unknown ones, values it doesn't take.

    As lenient as the widgets themselves: a blank value is unset, and rows
    (status lists, progress items, thresholds) may keep their older shapes.
    A number must be one (a gauge fails on ``"40"``).
    """
    if not isinstance(options, dict):
        return []
    schema = WIDGET_TYPE_SCHEMAS.get(widget_type) or {}
    specs = {spec["key"]: spec for spec in schema.get("options", [])}
    problems = []
    for key, value in options.items():
        spec = specs.get(key)
        if spec is None:
            problems.append(f"options.{key}: not an option of {widget_type}")
        elif value is None or value == "":
            continue
        elif spec["type"] == "select" and value not in spec.get("options", []):
            problems.append(f"options.{key}: {value!r} is not one of {spec.get('options')}")
        elif spec["type"] == "number":
            if not _is_number(value):
                problems.append(f"options.{key}: {value!r} is not a number")
            elif not spec.get("min", value) <= value <= spec.get("max", value):
                problems.append(
                    f"options.{key}: {value!r} is outside {spec.get('min')} to {spec.get('max')}"
                )
    return problems


def _widget_problems(
    config: dict[str, Any], widget: Widget, get_state: Callable[[str], State | None]
) -> list[str]:
    """What is wrong with a placed widget, short of rendering it."""
    widget_type = config.get("type")
    options = config.get("options") or {}
    problems = _stored_option_problems(str(widget_type), options)
    if widget_type == "html":
        source = options.get("html") if isinstance(options, dict) else None
        if not isinstance(source, str) or not source.strip():
            problems.append("options.html is empty: the cell says No HTML configured")
        else:
            problems.extend(template_problems(source))
            if "@keyframes" in source and not options.get("animate"):
                problems.append(
                    "the template has @keyframes but options.animate is off: it shows a still"
                )
    for entity_id in widget.get_entities():
        state = get_state(entity_id)
        if state is None:
            problems.append(f"{entity_id} does not exist")
        elif state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            problems.append(f"{entity_id} is {state.state}")
        elif (
            widget_type in _NUMERIC_WIDGETS
            and entity_id == config.get("entity_id")
            and not _is_numeric(state)
        ):
            problems.append(
                f"{entity_id} is {state.state!r}, not a number: a {widget_type} shows no value"
            )
    return problems


def _slot_summary(config: dict[str, Any]) -> dict[str, Any]:
    """A placed widget in a few fields: never its options.

    The agent sent them, and an html template echoed with every edit was
    most of what these tools returned. ``html_chars`` says a template is
    there; ``geekmagic__get_views`` with ``view`` reads it.
    """
    summary: dict[str, Any] = {"type": config.get("type")}
    if entity_id := widget_entity(config):
        summary["entity_id"] = entity_id
    for key in ("label", "color"):
        if config.get(key):
            summary[key] = config[key]
    options = config.get("options")
    if isinstance(options, dict) and isinstance(source := options.get("html"), str):
        summary["html_chars"] = len(source)
    return summary


def describe_view(
    hass: HomeAssistant,
    view: dict[str, Any],
    get_state: Callable[[str], State | None] | None = None,
) -> dict[str, Any]:
    """What each slot of ``view`` shows, and what is wrong with it."""
    get_state = get_state or hass.states.get
    layout = build_layout(view)
    by_slot: dict[int, dict[str, Any]] = {}
    hidden = []
    for config in view.get("widgets", []):
        slot = stored_slot(config)
        if slot is None or not 0 <= slot < len(layout.slots):
            hidden.append(config)
        else:
            by_slot[slot] = config

    slots = []
    for index, slot in enumerate(layout.slots):
        x1, y1, x2, y2 = slot.rect
        entry: dict[str, Any] = {"slot": index, "size": f"{x2 - x1}x{y2 - y1}"}
        problems: list[str] = []
        config = by_slot.get(index)
        if config is None:
            problems.append("empty")
        else:
            entry.update(_slot_summary(config))
            widget = build_widget(config)
            if widget is None:
                problems.append(f"unknown widget type {config.get('type')!r}: not shown")
            elif isinstance(widget, BrokenWidget):
                problems.append("the widget's options are invalid: the cell shows an error")
            else:
                problems.extend(_widget_problems(config, widget, get_state))
        if problems:
            entry["problems"] = problems
        slots.append(entry)

    description: dict[str, Any] = {
        "view_id": view.get("id"),
        "name": view.get("name"),
        "layout": view.get("layout"),
        "theme": view.get("theme"),
        "slots": slots,
    }
    if hidden:
        description["hidden_widgets"] = {
            "note": "outside this layout's slots: kept, not shown",
            "widgets": [{"slot": stored_slot(w), **_slot_summary(w)} for w in hidden],
        }
    return description


async def _async_report(
    hass: HomeAssistant,
    view: dict[str, Any],
    *,
    render: bool = True,
    draft: _Draft | None = None,
    sheet_frames: int = _SHEET_FRAMES,
) -> dict[str, Any]:
    """``describe_view``, plus what the render found and a link to it.

    What every write returns, so one call is one iteration: the agent
    renders after every change anyway. A render that fails leaves the
    report (and the saved change) standing, with ``render_error``.
    """
    get_state = draft.get_state if draft else None
    description = describe_view(hass, view, get_state)
    if not render:
        return description
    try:
        rendered = await _async_render(hass, view, draft, sheet_frames)
    except Exception as err:
        _LOGGER.exception("Error rendering view %s for an LLM", view.get("id"))
        description["render_error"] = f"{type(err).__name__}: {err}"
        return description
    for entry in description["slots"]:
        known = entry.get("problems", [])
        if new := [p for p in rendered.problems.get(entry["slot"], []) if p not in known]:
            entry["problems"] = [*known, *new]
    if (url := _async_publish_render(hass, rendered.png)) is not None:
        description["image_url"] = url
    if rendered.animated:
        description["animation"] = _animation_report(hass, rendered, view.get("id"))
    return description


def _animations_switch(hass: HomeAssistant, entry: ConfigEntry) -> str | None:
    """The entity id of a display's Animations switch."""
    return er.async_get(hass).async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_animations")


def _animation_report(
    hass: HomeAssistant, rendered: _Rendered, view_id: str | None = None
) -> dict[str, Any]:
    """An animated view's loop: its frames to look at, and whether displays play it."""
    report: dict[str, Any] = {"loop_seconds": rendered.loop_seconds, "fps": rendered.fps}
    displays = {}
    for entry in hass.config_entries.async_entries(DOMAIN):
        if view_id is None or view_id not in entry.options.get("assigned_views", []):
            continue
        if entry.options.get(CONF_ENABLE_ANIMATIONS, DEFAULT_ENABLE_ANIMATIONS):
            displays[_display_name(hass, entry)] = "plays it"
        else:
            switch = _animations_switch(hass, entry) or "its Animations switch"
            displays[_display_name(hass, entry)] = f"shows its first frame: {switch} is off"
    report["displays"] = displays or "on no display yet"
    if rendered.gif is None:
        report["problem"] = "a frame failed to render: displays get the still"
        return report
    size_kb = math.ceil(len(rendered.gif) / 1024)
    max_kb = MAX_IMAGE_SIZE // 1024
    report |= {"gif_kb": size_kb, "max_kb": max_kb}
    if len(rendered.gif) > MAX_IMAGE_SIZE:
        report["problem"] = (
            f"the GIF is {size_kb} KB, over the display's {max_kb} KB upload: it shows the "
            "first frame instead. Move less (smaller moving areas, flatter colours) or "
            "shorten loop_seconds"
        )
    if rendered.sheet is not None:
        report["frames"] = (
            f"{rendered.sheet_frames} of its {rendered.frame_count} frames, evenly spread over "
            "the loop, left to right then down (render_view's frames sets how many)"
        )
        if url := _async_publish_render(hass, rendered.sheet):
            report["frames_url"] = url
    if url := _async_publish_render(hass, rendered.gif, "gif"):
        report["gif_url"] = url
    return report


# =============================================================================
# Tools
# =============================================================================

_WIDGET_ARGS = (
    '{"slot": 0, "type": "gauge", "entity_id": "sensor.x", "label": "...", "color": '
    '"#rrggbb", "options": {...}}'
)


def _catalog_option(spec: dict[str, Any]) -> dict[str, Any]:
    """An option as the catalog lists it: only what tells an agent something."""
    option = {
        k: v
        for k, v in spec.items()
        if k not in ("placeholder", "label") and v is not None and v != ""
    }
    option["label"] = spec.get("label")
    if spec["type"] in _ITEM_FIELDS:
        option["row_fields"] = _ITEM_FIELDS[spec["type"]]
    return option


# What a widget's description and options leave out, that agents asked about
_WIDGET_NOTES = {
    "chart": (
        "the line is time-weighted averages (96 slices of the period); L and H are the "
        "lowest and highest values recorded, so H can sit above the line; the period tag "
        "names the span the history covers when that is shorter than the period"
    ),
    "weather": (
        "small cells shed bands: the forecast strip needs 130px of height, humidity joins "
        "the caption only while it fits, and a 3x3 tile shows icon and temperature only. "
        "show_high_low is today's high and low, from the forecast"
    ),
}


class GetCatalogTool(_ReadOnlyTool):
    """Layouts, themes and widget types with every option."""

    name = "geekmagic__get_catalog"
    title = "GeekMagic catalog"
    description = (
        "List the layouts (each slot's [x, y, w, h] on the 240x240 screen), themes and widget "
        "types of GeekMagic displays, with every widget option, its type and allowed values, "
        "and the html widget's template reference. Call this before creating or editing views."
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        widgets = {}
        for widget_type, schema in WIDGET_TYPE_SCHEMAS.items():
            in_options = _entity_in_options(widget_type)
            entry: dict[str, Any] = {"description": schema.get("description")}
            if schema.get("needs_entity"):
                entry["needs_entity"] = True
            if domains := schema.get("entity_domains"):
                entry["entity_domains"] = domains
            if widget_type in _NUMERIC_WIDGETS:
                entry["needs_numeric_entity"] = True
            if in_options:
                entry["entity_id"] = "optional: the entity the widget reads"
            if not schema.get("uses_label", True):
                entry["uses_label"] = False
            entry["options"] = [
                _catalog_option(spec)
                for spec in schema.get("options", [])
                if not (in_options and spec["key"] == "entity_id")
            ]
            if note := _WIDGET_NOTES.get(widget_type):
                entry["note"] = note
            widgets[widget_type] = entry
        widgets["html"]["template"] = TEMPLATE_REFERENCE
        return {
            "layouts": {
                layout_id: {
                    "name": LAYOUT_NAMES.get(layout_id, layout_id),
                    "slots": _layout_slots(layout_id),
                }
                for layout_id in LAYOUT_SLOT_COUNTS
            },
            "themes": dict(THEME_OPTIONS),
            "widget_types": widgets,
            "notes": {
                "slots": "[x, y, w, h] in px from the screen's top-left corner",
                "color": (
                    '"#rrggbb" or [r, g, b]. Without one, a widget takes its slot\'s accent '
                    "from the theme, which rotates by slot and only decorates: set a colour "
                    "when it means something"
                ),
                "icon": 'Material Design icon, "mdi:<name>"',
                "visible_when": "the option only applies when these other options match",
            },
        }


def _display_settings(options: Any) -> dict[str, Any]:
    """How a display moves between its views, and whether it plays animations."""
    return {
        # 0: it stays on a view until something else is shown
        "cycle_seconds": options.get(CONF_SCREEN_CYCLE_INTERVAL, DEFAULT_SCREEN_CYCLE_INTERVAL),
        "animations": bool(options.get(CONF_ENABLE_ANIMATIONS, DEFAULT_ENABLE_ANIMATIONS)),
    }


def _showing_note(options: Any, view: dict[str, Any], switch: str | None = None) -> str:
    """How long a display just switched to ``view`` stays on it, and how it shows it."""
    cycle = options.get(CONF_SCREEN_CYCLE_INTERVAL, DEFAULT_SCREEN_CYCLE_INTERVAL)
    count = len(options.get("assigned_views", []))
    if cycle and count > 1:
        note = f"on screen now for {cycle} s, then it cycles on through its {count} views"
    else:
        note = "on screen now, until something else is shown (it doesn't cycle)"
    animations = options.get(CONF_ENABLE_ANIMATIONS, DEFAULT_ENABLE_ANIMATIONS)
    if not animations and build_layout(view).has_animated_widgets():
        note += f"; {switch or 'its Animations switch'} is off, so it shows the view's first frame"
    return note


class GetViewsTool(_ReadOnlyTool):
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
                _display_name(hass, e)
                for e in entries
                if view_id in e.options.get("assigned_views", [])
            ]

        if ref := args.get("view"):
            view = _find_view(hass, ref)
            full = {k: v for k, v in view.items() if k not in ("created_at", "updated_at")}
            return {"view": full, "assigned_to": shown_on(view["id"])}

        views = [
            {
                "view_id": view["id"],
                "name": view.get("name"),
                "layout": view.get("layout"),
                "theme": view.get("theme"),
                "widgets": [
                    {"slot": stored_slot(w), "type": w.get("type")}
                    | ({"entity_id": entity_id} if (entity_id := widget_entity(w)) else {})
                    for w in view.get("widgets", [])
                ],
                "assigned_to": shown_on(view["id"]),
            }
            for view in _store(hass).get_views_list()
        ]
        displays = []
        for entry in entries:
            coordinator = _get_coordinator(hass, entry.entry_id)
            options = coordinator.options if coordinator else entry.options
            displays.append(
                {
                    "display_id": entry.entry_id,
                    "name": _display_name(hass, entry),
                    "online": bool(coordinator and coordinator.last_update_success),
                    "assigned_views": options.get("assigned_views", []),
                    "current_view_id": coordinator.current_view_id if coordinator else None,
                    **_display_settings(options),
                }
            )
        return {"views": views, "displays": displays}


class FindEntitiesTool(_ReadOnlyTool):
    """Entities a widget can show.

    Every entity, like the panel's picker, not only those exposed to
    Assist: these tools are for admins configuring displays, as Home
    Assistant's own admin API is not bounded by exposure either.
    """

    name = "geekmagic__find_entities"
    title = "Find entities for GeekMagic widgets"
    description = (
        "Find Home Assistant entities to put in widgets, by words in their id, name or "
        "area, by domain, or by the widget type that will show them (a gauge only gets "
        "entities whose state is a number). Each comes with its state, unit, device class, "
        "area and integration (a weather entity also with its temperature)."
    )
    parameters = vol.Schema(
        {
            vol.Optional("query", description="Words to match in the id, name or area"): str,
            vol.Optional("domain", description='Entity domain, e.g. "sensor"'): str,
            vol.Optional("widget_type", description="Only entities this widget type accepts"): str,
            vol.Optional("limit", description="Maximum results (default 30)"): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=200)
            ),
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        domains: list[str] | None = None
        widget_type = args.get("widget_type")
        if widget_type:
            domains = WIDGET_TYPE_SCHEMAS.get(widget_type, {}).get("entity_domains")
        if domain := args.get("domain"):
            domains = [domain]
        numeric = widget_type in _NUMERIC_WIDGETS
        words = str(args.get("query", "")).lower().split()
        limit = args.get("limit", 30)
        area_of = _area_names(hass)
        registry = er.async_get(hass)

        # Whole-word hits first: "temp" should rank temperature sensors
        # above an "attempted" backup sensor.
        ranked: list[tuple[int, str, dict[str, Any]]] = []
        for state in hass.states.async_all(domains):
            if numeric and not _is_numeric(state):
                continue
            name = str(state.attributes.get("friendly_name", ""))
            area = area_of(state.entity_id)
            haystack = f"{state.entity_id} {name} {area or ''}".lower()
            if any(word not in haystack for word in words):
                continue
            word_starts = re.findall(r"[a-z0-9]+", haystack)
            misses = sum(not any(token.startswith(word) for token in word_starts) for word in words)
            entity = {
                "entity_id": state.entity_id,
                "name": name,
                "state": state.state,
                "unit": state.attributes.get("unit_of_measurement"),
                "device_class": state.attributes.get("device_class"),
            }
            if area:
                entity["area"] = area
            # Tells apart entities that read alike (a demo weather and a real one)
            if (entry := registry.async_get(state.entity_id)) is not None:
                entity["integration"] = entry.platform
            if state.domain == "weather":
                entity["temperature"] = state.attributes.get("temperature")
            ranked.append((misses, state.entity_id, entity))
        ranked.sort(key=lambda r: r[:2])
        return {"entities": [r[2] for r in ranked[:limit]], "total": len(ranked)}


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
            vol.Optional("theme", description="Theme id (default watchos)"): str,
            vol.Optional(
                "widgets",
                description=f"Widgets, one per slot, as geekmagic__set_widget takes them: "
                f"[{_WIDGET_ARGS}, ...]",
            ): [dict],
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        layout = args.get("layout", LAYOUT_GRID_2X2)
        theme = args.get("theme", THEME_WATCHOS)
        errors = _layout_theme_errors(layout, theme)
        _raise(errors, "View not created")
        widgets: list[dict[str, Any]] = []
        for index, item in enumerate(args.get("widgets") or []):
            where = f"widgets[{index}]."
            if not isinstance(item, dict):
                errors.append(f"{where[:-1]}: expected a widget, as geekmagic__set_widget takes it")
            elif widget := _widget_from_args(hass, {"layout": layout}, item, errors, where):
                if _slot_widget({"widgets": widgets}, widget["slot"]) is not None:
                    errors.append(f"{where}slot: slot {widget['slot']} has two widgets")
                widgets.append(widget)
        _raise(errors, "View not created")
        widgets.sort(key=lambda w: w["slot"])
        store = _store(hass)
        view_id = await store.async_create_view(
            name=args["name"], layout=layout, theme=theme, widgets=widgets
        )
        view = store.get_view(view_id)
        assert view is not None
        return await _async_report(hass, view, render=bool(widgets))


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
        source = _find_view(hass, args["view"])
        store = _store(hass)
        view_id = await store.async_duplicate_view(source["id"], args.get("name"))
        view = store.get_view(view_id) if view_id else None
        assert view is not None
        return await _async_report(hass, view, render=False)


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
            vol.Optional("theme", description="New theme id"): str,
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        view = _find_view(hass, args["view"])
        _raise(_layout_theme_errors(args.get("layout"), args.get("theme")))
        updates = {k: args[k] for k in ("name", "layout", "theme") if k in args}
        await _async_save_view(hass, view["id"], **updates)
        return await _async_report(hass, view, render=bool(set(updates) - {"name"}))


class SetWidgetTool(GeekMagicTool):
    """Put a widget in a slot, replacing what is there."""

    name = "geekmagic__set_widget"
    title = "Set a GeekMagic widget"
    hints: ClassVar[dict[str, bool]] = {"idempotent": True}
    description = (
        "Put a widget in a slot of a GeekMagic view, replacing whatever is there. Options are "
        "the widget type's options from geekmagic__get_catalog; leave out those you don't "
        "need (they take their default). To change part of a widget, use "
        "geekmagic__edit_widget. Returns the render (see geekmagic__render_view)."
    )
    parameters = vol.Schema(
        {
            vol.Required("view", description="View id or name"): str,
            vol.Required("slot", description="Slot index, from 0"): vol.Coerce(int),
            vol.Required("type", description="Widget type"): str,
            vol.Optional("entity_id", description="Entity the widget shows"): str,
            vol.Optional("label", description="Caption (default: the entity name)"): str,
            vol.Optional("color", description='Accent colour, "#rrggbb"'): str,
            vol.Optional("options", description="Widget options, by key"): dict,
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        view = _find_view(hass, args["view"])
        widget = validate_widget(hass, view, args["slot"], args)
        await _async_save_view(hass, view["id"], widgets=_with_widget(view, widget))
        return await _async_report(hass, view)


class EditWidgetTool(GeekMagicTool):
    """Change part of a widget, keeping the rest."""

    name = "geekmagic__edit_widget"
    title = "Edit a GeekMagic widget"
    description = (
        "Change part of the widget in a slot of a GeekMagic view and keep the rest. options "
        "are merged into its options (null removes one); entity_id, label and color replace "
        '("" removes them); html_edits change an html template in place: each '
        '{"old": ..., "new": ...} replaces text that must occur exactly once, in order. Use '
        "it rather than resending a whole template. Nothing is saved if one change fails. "
        "Returns the render (see geekmagic__render_view)."
    )
    parameters = vol.Schema(
        {
            vol.Required("view", description="View id or name"): str,
            vol.Required("slot", description="Slot index, from 0"): vol.Coerce(int),
            vol.Optional("entity_id", description='New entity ("" removes it)'): str,
            vol.Optional("label", description='New caption ("" removes it)'): str,
            vol.Optional("color", description='New accent colour, "#rrggbb" ("" removes it)'): str,
            vol.Optional(
                "options", description="Options to change, by key; null removes one"
            ): dict,
            vol.Optional(
                "html_edits",
                description='Template edits, in order: [{"old": "exact text", "new": "text"}]',
            ): [dict],
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        view = _find_view(hass, args["view"])
        errors: list[str] = []
        widget = _patched_widget(hass, view, args, errors, "")
        _raise(errors, "Widget not saved")
        assert widget is not None
        await _async_save_view(hass, view["id"], widgets=_with_widget(view, widget))
        return await _async_report(hass, view)


class ClearWidgetTool(GeekMagicTool):
    """Empty a slot."""

    name = "geekmagic__clear_widget"
    title = "Clear a GeekMagic widget"
    hints: ClassVar[dict[str, bool]] = {"idempotent": True}
    description = "Remove the widget from a slot of a GeekMagic view. Returns the render."
    parameters = vol.Schema(
        {
            vol.Required("view", description="View id or name"): str,
            vol.Required("slot", description="Slot index, from 0"): vol.Coerce(int),
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        view = _find_view(hass, args["view"])
        widgets = [w for w in view.get("widgets", []) if stored_slot(w) != args["slot"]]
        await _async_save_view(hass, view["id"], widgets=widgets)
        return await _async_report(hass, view)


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
        view = _find_view(hass, args["view"])
        if displays := [
            _display_name(hass, entry)
            for entry in hass.config_entries.async_entries(DOMAIN)
            if view["id"] in entry.options.get("assigned_views", [])
        ]:
            raise HomeAssistantError(
                f'"{view.get("name")}" is assigned to {", ".join(displays)}: take it off '
                "first with geekmagic__assign_views (remove)"
            )
        await _store(hass).async_delete_view(view["id"])
        return {"deleted": view["id"], "name": view.get("name")}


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
        entry = _find_display(hass, args["display"])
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
            assigned = [_find_view(hass, ref)["id"] for ref in args["views"]]
        for ref in args.get("remove", []):
            # A view deleted elsewhere is still taken off by its id
            view_id = ref if ref in assigned else _find_view(hass, ref)["id"]
            assigned = [v for v in assigned if v != view_id]
        for ref in args.get("add", []):
            assigned.append(_find_view(hass, ref)["id"])
        assigned = list(dict.fromkeys(assigned))

        coordinator = _get_coordinator(hass, entry.entry_id)
        show = _find_view(hass, args["show"])["id"] if "show" in args else None
        if show is not None and show not in assigned:
            raise HomeAssistantError(
                f"Nothing changed: show {args['show']} isn't in the display's new list"
            )
        if show is not None and coordinator is None:
            raise HomeAssistantError(
                f"Nothing changed: {entry.title} isn't connected ({entry.state.value})"
            )
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, "assigned_views": assigned}
        )
        if show is not None and coordinator is not None:
            # The options listener hands the coordinator its new list
            await asyncio.sleep(0)
            await coordinator.async_show_view(show)
        store = _store(hass)
        result = {
            "display_id": entry.entry_id,
            "name": _display_name(hass, entry),
            "assigned_views": [
                {"view_id": view_id, "name": (store.get_view(view_id) or {}).get("name")}
                for view_id in assigned
            ],
            "current_view_id": coordinator.current_view_id if coordinator else None,
            **_display_settings(entry.options),
        }
        if show is not None:
            result["showing"] = _showing_note(
                entry.options, _find_view(hass, show), _animations_switch(hass, entry)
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
        entry = _find_display(hass, args["display"])
        view = _find_view(hass, args["view"])
        coordinator = _get_coordinator(hass, entry.entry_id)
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
            "showing": _showing_note(entry.options, view, _animations_switch(hass, entry)),
            **_display_settings(entry.options),
        }


class RenderViewTool(_ReadOnlyTool):
    """Render a view, as saved or with unsaved changes: a report and a link to the image."""

    name = "geekmagic__render_view"
    title = "Render a GeekMagic view"
    description = (
        "Render a GeekMagic view exactly as a display would show it, without saving anything. "
        "Try changes before saving them: set_widgets and edit_widgets take what "
        "geekmagic__set_widget and geekmagic__edit_widget take (plus slot), with layout, theme "
        "and clear_slots. Test values: states, forecasts and histories stand in for the real "
        "ones, to see long, negative, unavailable or missing values. Returns each slot's size, "
        "widget and problems, listed only when there are some (missing, unavailable or "
        "non-numeric entities, invalid options, template errors, text running past the cell, "
        "empty slots), and image_url: a link to the 240x240 PNG, valid for 10 minutes, for "
        "clients that can fetch URLs. A view with animated widgets also gets animation: its "
        "loop, frames_url (frames across the loop in one image), gif_url, and whether the GIF "
        "fits the display's upload."
    )
    parameters = vol.Schema(
        {
            vol.Required("view", description="View id or name"): str,
            vol.Optional("layout", description="Unsaved layout id"): str,
            vol.Optional("theme", description="Unsaved theme id"): str,
            vol.Optional("set_widgets", description=f"Unsaved widgets: [{_WIDGET_ARGS}, ...]"): [
                dict
            ],
            vol.Optional(
                "edit_widgets",
                description='Unsaved edits: [{"slot": 0, "options": {...}, "html_edits": [...]}]',
            ): [dict],
            vol.Optional("clear_slots", description="Slots to show empty"): [vol.Coerce(int)],
            vol.Optional(
                "states",
                description='Stand-in states: {"sensor.x": "-12.5"} or {"sensor.x": '
                '{"state": "21", "attributes": {...}}}; attributes merge over the real ones '
                "(null removes one), and an unavailable state drops the readings, as in Home "
                "Assistant",
            ): dict,
            vol.Optional(
                "forecasts",
                description='Stand-in daily forecasts: {"weather.x": [{"datetime": '
                '"2026-12-03", "condition": "rainy", "temperature": 9, "templow": 2}, ...]}',
            ): dict,
            vol.Optional(
                "histories",
                description='Stand-in histories for charts and history(): {"sensor.x": [12.5, '
                '13.1, ...]} oldest first, or {"sensor.x": {"values": [...], "hours": 7}} for '
                "one that covers only its last 7 hours; [] for none",
            ): dict,
            vol.Optional(
                "frames",
                description="For an animated view: how many of its frames frames_url shows "
                "(default 8; more to check a short cycle or the loop's seam)",
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=60)),
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        draft = _draft(hass, _find_view(hass, args["view"]), args)
        report = await _async_report(
            hass, draft.view, draft=draft, sheet_frames=args.get("frames", _SHEET_FRAMES)
        )
        if note := draft.note():
            report["draft"] = note
        return report


class EvalTemplateTool(_ReadOnlyTool):
    """An html template's output, as text."""

    name = "geekmagic__eval_template"
    title = "Evaluate a GeekMagic html template"
    description = (
        "Evaluate an html widget template and return the HTML it outputs, as text, with its "
        "problems: to see what history(), forecast() or an entity's attributes hold before "
        "drawing with them. The template language is the html widget's (the catalog's "
        "template reference), not Home Assistant's template engine. With view and slot it runs "
        "in that cell (its size, theme and slot accent), on the slot's own template and entity "
        "unless template or entity_id are given. Takes stand-in states, forecasts and "
        "histories like geekmagic__render_view. Saves nothing."
    )
    parameters = vol.Schema(
        {
            vol.Optional(
                "template",
                description="The template, as options.html takes it (default: the slot's)",
            ): str,
            vol.Optional("view", description="View id or name, to run in one of its cells"): str,
            vol.Optional("slot", description="That view's slot"): vol.Coerce(int),
            vol.Optional(
                "entity_id", description="The widget's entity (state, name, unit, attributes)"
            ): str,
            vol.Optional("states", description="Stand-in states, as render_view takes them"): dict,
            vol.Optional(
                "forecasts", description="Stand-in forecasts, as render_view takes them"
            ): dict,
            vol.Optional(
                "histories", description="Stand-in histories, as render_view takes them"
            ): dict,
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        errors: list[str] = []
        stand_ins = _stand_in_states(hass, args["states"], errors) if "states" in args else {}
        forecasts = _stand_in_forecasts(args["forecasts"], errors) if "forecasts" in args else {}
        histories = _stand_in_histories(args["histories"], errors) if "histories" in args else {}
        cell = {"layout": LAYOUT_FULLSCREEN, "theme": THEME_WATCHOS}
        slot = 0
        saved: dict[str, Any] = {}
        if ref := args.get("view"):
            view = _find_view(hass, ref)
            cell = {"layout": view.get("layout"), "theme": view.get("theme")}
            count = LAYOUT_SLOT_COUNTS.get(str(view.get("layout")), 1)
            if not isinstance(args.get("slot"), int) or not 0 <= args["slot"] < count:
                errors.append(f"slot: which slot of {view.get('name')} to run in, 0 to {count - 1}")
            else:
                slot = args["slot"]
                found = _slot_widget(view, slot) or {}
                saved = found if found.get("type") == "html" else {}
        elif "slot" in args:
            errors.append("slot: give view too")
        template = args.get("template")
        if template is None:
            template = (saved.get("options") or {}).get("html")
            if not isinstance(template, str):
                errors.append(
                    "template: give one (that slot has no html template)"
                    if args.get("view")
                    else "template: give one, or view and slot to run that cell's"
                )
        entity_id = args.get("entity_id") or widget_entity(saved)
        if entity_id and entity_id not in stand_ins:
            _check_entity(hass, entity_id, "entity_id", errors)
        _raise(errors, "Not evaluated")
        assert isinstance(template, str)
        if syntax := template_syntax_error(template):
            return {"output": "", "problems": [syntax]}

        config = {
            "type": "html",
            "slot": slot,
            "options": {"html": template} | ({"entity_id": entity_id} if entity_id else {}),
        }
        layout = build_layout({**cell, "widgets": [config]})
        widget = layout.slots[slot].widget
        assert isinstance(widget, HtmlWidget)
        get_state = _state_getter(hass, stand_ins) or hass.states.get
        problems = _widget_problems(config, widget, get_state)

        await async_engine_ready(hass)
        inputs = FrameInputs(hass, fetch_timeout=PREVIEW_IMAGE_TIMEOUT, quiet=True)
        await inputs.async_gather([widget])
        inputs.weather_forecasts.update(forecasts)
        _apply_histories(inputs, [widget], histories)
        now = dt_util.now()
        x1, y1, x2, y2 = layout.slots[slot].rect

        def _evaluate() -> str:
            states = assemble_widget_states(layout, get_state, inputs, now)
            ctx = CellContext(x2 - x1, y2 - y1, slot, layout.theme)
            return widget.render_source(ctx, states.get(slot, WidgetState()))

        try:
            output = await hass.async_add_executor_job(_evaluate)
        except Exception as err:
            problems.append(template_error(err))
            output = ""
        output = _DATA_URI.sub("data:…", output)
        if len(output) > MAX_TEMPLATE_OUTPUT:
            rest = len(output) - MAX_TEMPLATE_OUTPUT
            output = f"{output[:MAX_TEMPLATE_OUTPUT]}… ({rest} more characters)"
        result: dict[str, Any] = {"output": output, "cell": f"{x2 - x1}x{y2 - y1}"}
        if problems:
            result["problems"] = list(dict.fromkeys(problems))
        return result


_TOOLS: list[type[GeekMagicTool]] = [
    GetCatalogTool,
    GetViewsTool,
    FindEntitiesTool,
    RenderViewTool,
    EvalTemplateTool,
    CreateViewTool,
    DuplicateViewTool,
    UpdateViewTool,
    SetWidgetTool,
    EditWidgetTool,
    ClearWidgetTool,
    DeleteViewTool,
    AssignViewsTool,
    ShowViewTool,
]


# =============================================================================
# Rendered images, served for a few minutes behind a short link
# =============================================================================


@dataclass
class _Rendered:
    """A view's still, what its widgets could not draw, and its loop if it animates."""

    png: bytes
    problems: dict[int, list[str]]
    animated: bool = False
    loop_seconds: float = 0.0
    fps: int = 0
    frame_count: int = 0
    gif: bytes | None = None  # None while animated: a frame failed
    sheet: bytes | None = None
    sheet_frames: int = 0


async def _async_render(
    hass: HomeAssistant,
    view: dict[str, Any],
    draft: _Draft | None = None,
    sheet_frames: int = _SHEET_FRAMES,
) -> _Rendered:
    """``view`` as a device showing it is sent: the still as a PNG, and its GIF.

    Through the device's own frame pipeline (``frame``), like the panel's
    preview (``websocket.ws_preview_render``), unless a draft's stand-in
    states, forecasts or histories replace some inputs. With it, by slot,
    what the widgets could not draw (a template error, a widget that
    failed) and text that runs past its cell. A view with animated
    widgets also gets the GIF a display with Animations on is sent, and
    a sheet of its frames.
    """
    await async_engine_ready(hass)
    layout = build_layout(view)
    widgets = layout_widgets(layout)
    inputs = FrameInputs(hass, fetch_timeout=PREVIEW_IMAGE_TIMEOUT, quiet=True)
    # Templates render last, in the event loop, with no await before
    # the executor job below.
    await inputs.async_gather(widgets)
    if draft is not None and draft.forecasts:
        inputs.weather_forecasts.update(draft.forecasts)
    if draft is not None and draft.histories:
        _apply_histories(inputs, widgets, draft.histories)
    if draft is not None:
        _drop_unavailable_pictures(inputs, draft.get_state)
    get_state = draft.get_state if draft is not None else None
    now = dt_util.now()
    problems: dict[int, list[str]] = {}

    def _render() -> _Rendered:
        renderer = Renderer()
        if get_state is None:
            states = inputs.widget_states(layout)
        else:
            states = assemble_widget_states(layout, get_state, inputs, now)
        png = renderer.to_png(render_still(renderer, layout, states, problems))
        # What the image shows but nothing raised: text the cell cuts
        for warning in cell_warnings(layout, states):
            texts = ", ".join(
                f'"{text}" by {px}px' if px else f'"{text}"'
                for text, px in zip(
                    warning.items,
                    warning.past_px or (0,) * len(warning.items),
                    strict=True,
                )
            )
            where = (
                "runs past the side of the cell"
                if warning.kind == "overflow"
                else "is cut off by the top or bottom of the cell"
            )
            problems.setdefault(warning.slot, []).append(f"text {where}: {texts}")
        rendered = _Rendered(png, problems)
        if layout.has_animated_widgets():
            loops = [
                seconds
                for slot in layout.slots
                if slot.widget is not None
                and slot.widget.is_animated()
                and (seconds := slot.widget.animation_seconds())
            ]
            timing = frame_timing(max(loops, default=None))
            rendered.animated = True
            rendered.loop_seconds = timing.loop_seconds
            rendered.fps = timing.fps
            rendered.frame_count = timing.frame_count
            if (animation := render_animated(renderer, layout, states)) is not None:
                rendered.gif = animation.gif
                rendered.sheet_frames = min(sheet_frames, len(animation.frames))
                rendered.sheet = _frame_sheet(renderer, animation.frames, rendered.sheet_frames)
        return rendered

    return await hass.async_add_executor_job(_render)


def _drop_unavailable_pictures(
    inputs: FrameInputs, get_state: Callable[[str], State | None] | None
) -> None:
    """A camera or player stood in as unavailable shows no picture, as a real one."""
    if get_state is None:
        return
    for images in (inputs.camera_images, inputs.media_images):
        for entity_id in list(images):
            if (state := get_state(entity_id)) is not None and state.state == STATE_UNAVAILABLE:
                del images[entity_id]


def _frame_sheet(renderer: Renderer, frames: list[PILImage.Image], count: int) -> bytes:
    """``count`` frames spread evenly over the loop, in one PNG grid."""
    count = max(1, min(count, len(frames)))
    picks = [frames[index * len(frames) // count] for index in range(count)]
    columns = min(_SHEET_COLUMNS if count <= _SHEET_FRAMES else _SHEET_COLUMNS + 1, count)
    rows = math.ceil(count / columns)
    width, height = renderer.width, renderer.height
    sheet = PILImage.new(
        "RGB",
        (
            columns * width + (columns - 1) * _SHEET_GAP_PX,
            rows * height + (rows - 1) * _SHEET_GAP_PX,
        ),
        (96, 96, 96),
    )
    for index, frame in enumerate(picks):
        row, column = divmod(index, columns)
        position = (column * (width + _SHEET_GAP_PX), row * (height + _SHEET_GAP_PX))
        sheet.paste(renderer.finalize(frame), position)
    buffer = BytesIO()
    sheet.save(buffer, format="PNG")
    return buffer.getvalue()


@callback
def _async_publish_render(hass: HomeAssistant, image: bytes, ext: str = "png") -> str | None:
    """Keep ``image`` (a PNG, or a GIF) for ``RENDER_TTL`` and return a short link to it.

    The link is a capability, like the camera proxy's access tokens: an
    unguessable token (128 bits) that serves this one image, without an
    auth header, for ten minutes. Short, because an agent copies it into
    whatever fetches images for it (a signed path's JWT was ~300 more
    characters to copy exactly). None when the view isn't served (no
    HTTP at setup).
    """
    if not hass.data.get(DATA_RENDER_VIEW):
        return None
    renders = hass.data.setdefault(DATA_RENDERS, {})
    now = time.monotonic()
    for name in [n for n, (expires, _) in renders.items() if expires < now]:
        del renders[name]
    while len(renders) >= MAX_RENDERS:
        del renders[next(iter(renders))]
    name = f"{secrets.token_urlsafe(16)}.{ext}"
    renders[name] = (now + RENDER_TTL.total_seconds(), image)

    return f"{_base_url(hass)}{RENDER_URL.format(name=name)}"


def _base_url(hass: HomeAssistant) -> str:
    """The origin the caller used (MCP), else Home Assistant's configured URL."""
    from homeassistant.helpers.http import current_request  # noqa: PLC0415
    from homeassistant.helpers.network import NoURLAvailableError, get_url  # noqa: PLC0415

    if (request := current_request.get()) is not None:
        return str(request.url.origin())
    try:
        return get_url(hass)
    except NoURLAvailableError:
        return ""


class RenderImageView(HomeAssistantView):
    """Serves a render to whoever holds its link (``_async_publish_render``)."""

    url = RENDER_URL
    name = "api:geekmagic:render"
    requires_auth = False

    async def get(self, request: web.Request, name: str) -> web.Response:
        """The image, or 404 once it expired."""
        hass = request.app[KEY_HASS]
        render = hass.data.get(DATA_RENDERS, {}).get(name)
        if render is None or render[0] < time.monotonic():
            return web.Response(status=404)
        return web.Response(
            body=render[1],
            content_type=_RENDER_TYPES[name.rpartition(".")[2]],
            headers={"Cache-Control": "no-store"},
        )
