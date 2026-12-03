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

import logging
import re
import secrets
import time
from datetime import timedelta
from typing import TYPE_CHECKING, Any, ClassVar

import voluptuous as vol
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import llm
from homeassistant.helpers.http import KEY_HASS
from homeassistant.util.hass_dict import HassKey

from .cellcheck import cell_warnings
from .const import (
    DOMAIN,
    LAYOUT_GRID_2X2,
    LAYOUT_NAMES,
    LAYOUT_SLOT_COUNTS,
    THEME_OPTIONS,
    THEME_WATCHOS,
)
from .engine_probe import async_engine_ready
from .frame import FrameInputs
from .renderer import Renderer
from .view import build_layout, layout_widgets, render_still
from .websocket import (
    PREVIEW_IMAGE_TIMEOUT,
    _get_coordinator,
    _notify_coordinators_of_view_change,
)
from .widgets import WIDGET_CLASSES, WIDGET_TYPE_SCHEMAS, build_widget, stored_slot
from .widgets.base import BrokenWidget
from .widgets.html import TEMPLATE_REFERENCE, template_problems, template_syntax_error

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.config_entries import ConfigEntry

    from .store import GeekMagicStore
    from .widgets.base import Widget

_LOGGER = logging.getLogger(__name__)

# Rendered PNGs, by unguessable token, until they expire.
DATA_RENDERS: HassKey[dict[str, tuple[float, bytes]]] = HassKey(f"{DOMAIN}_llm_renders")
DATA_RENDER_VIEW: HassKey[bool] = HassKey(f"{DOMAIN}_llm_render_view")
RENDER_URL = "/api/geekmagic/render/{token}.png"
RENDER_TTL = timedelta(minutes=10)
MAX_RENDERS = 20

_HEX_COLOR = re.compile(r"^#?([0-9a-fA-F]{6})$")

API_PROMPT = """\
GeekMagic displays: the geekmagic__ tools build and edit what they show.
- A display is a 240x240 px screen, about 3 cm wide, read from up to a metre \
away. It shows one view at a time and cycles through the views assigned to it.
- A view has a layout (how the screen is split into slots), a theme, and one \
widget per slot. Slots are numbered from 0; the catalog gives each slot's \
position and size.
- Start with geekmagic__get_catalog (layouts, themes, widget types and their \
options) and geekmagic__get_views (views and displays). Find entity ids with \
geekmagic__find_entities; never guess one.
- Fewer, bigger cells read better: prefer 2-4 slots. A widget's label is \
optional; leave it out unless the entity name is unclear.
- An html widget draws your own HTML/CSS. Read the catalog's template \
reference for it first: its templates are Jinja with their own data \
functions and helpers, not Home Assistant's templates.
- Colour comes from the theme (watchos unless the user wants another). Set a \
widget's colour only when the colour means something. The night theme is \
monochrome: it ignores widget colours.
- A display shows every change to a view assigned to it at once. To rework \
such a view, copy it with geekmagic__duplicate_view, edit and render the \
copy, then assign the copy in its place (deleting the old one is up to the \
user, in the panel), unless the user asked to change it in place.
- A new view shows nowhere until it is assigned to a display \
(geekmagic__assign_views, which replaces the display's list). \
geekmagic__show_view switches a display to one of its assigned views now.
- After changing a view, call geekmagic__render_view and fix every problem it \
reports. If you can fetch URLs, look at the image it links to.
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


def _layout_slots(layout_id: str) -> list[dict[str, int]]:
    """Each slot's box on the 240x240 screen, in px from the top-left corner."""
    layout = build_layout({"layout": layout_id, "widgets": [{"type": "text"}]})
    return [
        {"x": x1, "y": y1, "w": x2 - x1, "h": y2 - y1}
        for x1, y1, x2, y2 in (slot.rect for slot in layout.slots)
    ]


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


def _check_layout_theme(layout: str | None, theme: str | None) -> None:
    errors = []
    if layout is not None and layout not in LAYOUT_SLOT_COUNTS:
        errors.append(f"layout: one of {', '.join(LAYOUT_SLOT_COUNTS)}")
    if theme is not None and theme not in THEME_OPTIONS:
        errors.append(f"theme: one of {', '.join(THEME_OPTIONS)}")
    if errors:
        raise HomeAssistantError("Not saved:\n- " + "\n- ".join(errors))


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


def _widget_problems(hass: HomeAssistant, config: dict[str, Any], widget: Widget) -> list[str]:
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
    for entity_id in widget.get_entities():
        state = hass.states.get(entity_id)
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


def describe_view(hass: HomeAssistant, view: dict[str, Any]) -> dict[str, Any]:
    """What each slot of ``view`` shows, and what is wrong with it."""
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
            entry["widget"] = {
                k: config[k] for k in ("type", "label", "color", "options") if config.get(k)
            }
            if entity_id := widget_entity(config):
                entry["widget"]["entity_id"] = entity_id
            widget = build_widget(config)
            if widget is None:
                problems.append(f"unknown widget type {config.get('type')!r}: not shown")
            elif isinstance(widget, BrokenWidget):
                problems.append("the widget's options are invalid: the cell shows an error")
            else:
                problems.extend(_widget_problems(hass, config, widget))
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
            "note": "outside this layout's slots, kept but not shown",
            "widgets": hidden,
        }
    return description


# =============================================================================
# Tools
# =============================================================================


class GetCatalogTool(_ReadOnlyTool):
    """Layouts, themes and widget types with every option."""

    name = "geekmagic__get_catalog"
    title = "GeekMagic catalog"
    description = (
        "List the layouts (each slot's position and size on the 240x240 screen), themes "
        "and widget types of GeekMagic displays, with every widget option, its type and "
        "allowed values, and the html widget's template reference. Call this before "
        "creating or editing views."
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        widgets = {}
        for widget_type, schema in WIDGET_TYPE_SCHEMAS.items():
            options = []
            for spec in schema.get("options", []):
                option = {k: v for k, v in spec.items() if k not in ("label", "placeholder")}
                option["label"] = spec.get("label")
                if spec["type"] in _ITEM_FIELDS:
                    option["row_fields"] = _ITEM_FIELDS[spec["type"]]
                options.append(option)
            widgets[widget_type] = {
                "description": schema.get("description"),
                "needs_entity": bool(schema.get("needs_entity")),
                "entity_domains": schema.get("entity_domains"),
                "uses_label": schema.get("uses_label", True),
                "options": options,
            }
            if widget_type in _NUMERIC_WIDGETS:
                widgets[widget_type]["needs_numeric_entity"] = True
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
            "value_formats": {
                "color": '"#rrggbb" or [r, g, b] (saved as [r, g, b])',
                "icon": 'Material Design icon, "mdi:<name>"',
                "visible_when": "the option only applies when these other options match",
            },
        }


class GetViewsTool(_ReadOnlyTool):
    """Every view and every display."""

    name = "geekmagic__get_views"
    title = "List GeekMagic views and displays"
    description = (
        "List every GeekMagic view (layout, theme, widgets per slot) and every display "
        "(its assigned views, the view on screen, whether it is online)."
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        views = [
            {k: v for k, v in view.items() if k not in ("created_at", "updated_at")}
            for view in _store(hass).get_views_list()
        ]
        displays = []
        for entry in hass.config_entries.async_entries(DOMAIN):
            coordinator = _get_coordinator(hass, entry.entry_id)
            options = coordinator.options if coordinator else entry.options
            displays.append(
                {
                    "display_id": entry.entry_id,
                    "name": _display_name(hass, entry),
                    "online": bool(coordinator and coordinator.last_update_success),
                    "assigned_views": options.get("assigned_views", []),
                    "current_view_id": coordinator.current_view_id if coordinator else None,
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
        "entities whose state is a number)."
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
            ranked.append((misses, state.entity_id, entity))
        ranked.sort(key=lambda r: r[:2])
        return {"entities": [r[2] for r in ranked[:limit]], "total": len(ranked)}


class CreateViewTool(GeekMagicTool):
    """Create an empty view."""

    name = "geekmagic__create_view"
    title = "Create a GeekMagic view"
    hints: ClassVar[dict[str, bool]] = {"destructive": False}
    description = (
        "Create a GeekMagic view with a layout and theme. It starts empty: fill its "
        "slots with geekmagic__set_widget, then assign it to a display."
    )
    parameters = vol.Schema(
        {
            vol.Required("name", description="View name"): str,
            vol.Optional("layout", description="Layout id (default grid_2x2)"): str,
            vol.Optional("theme", description="Theme id (default watchos)"): str,
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        layout = args.get("layout", LAYOUT_GRID_2X2)
        theme = args.get("theme", THEME_WATCHOS)
        _check_layout_theme(layout, theme)
        store = _store(hass)
        view_id = await store.async_create_view(name=args["name"], layout=layout, theme=theme)
        view = store.get_view(view_id)
        assert view is not None
        return describe_view(hass, view)


class DuplicateViewTool(GeekMagicTool):
    """Copy a view, to rework it without touching the original."""

    name = "geekmagic__duplicate_view"
    title = "Duplicate a GeekMagic view"
    hints: ClassVar[dict[str, bool]] = {"destructive": False}
    description = (
        "Copy a GeekMagic view (layout, theme and widgets). Edit the copy to rework a "
        "view without changing what displays show, then assign the copy when it is done."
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
        return describe_view(hass, view)


class UpdateViewTool(GeekMagicTool):
    """Rename a view, or change its layout or theme."""

    name = "geekmagic__update_view"
    title = "Update a GeekMagic view"
    hints: ClassVar[dict[str, bool]] = {"idempotent": True}
    description = (
        "Rename a GeekMagic view or change its layout or theme. Widgets keep their slot "
        "numbers; those beyond the new layout's slots are kept but hidden."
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
        _check_layout_theme(args.get("layout"), args.get("theme"))
        updates = {k: args[k] for k in ("name", "layout", "theme") if k in args}
        await _async_save_view(hass, view["id"], **updates)
        return describe_view(hass, view)


class SetWidgetTool(GeekMagicTool):
    """Put a widget in a slot, replacing what is there."""

    name = "geekmagic__set_widget"
    title = "Set a GeekMagic widget"
    hints: ClassVar[dict[str, bool]] = {"idempotent": True}
    description = (
        "Put a widget in a slot of a GeekMagic view, replacing whatever is there. "
        "Options are the widget type's options from geekmagic__get_catalog; leave out "
        "those you don't need (they take their default)."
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
        slot = args["slot"]
        widget = validate_widget(hass, view, slot, args)
        widgets = [w for w in view.get("widgets", []) if stored_slot(w) != slot]
        widgets.append(widget)
        widgets.sort(key=lambda w: stored_slot(w) or 0)
        await _async_save_view(hass, view["id"], widgets=widgets)
        return describe_view(hass, view)


class ClearWidgetTool(GeekMagicTool):
    """Empty a slot."""

    name = "geekmagic__clear_widget"
    title = "Clear a GeekMagic widget"
    hints: ClassVar[dict[str, bool]] = {"idempotent": True}
    description = "Remove the widget from a slot of a GeekMagic view."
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
        return describe_view(hass, view)


class AssignViewsTool(GeekMagicTool):
    """Set the views a display cycles through."""

    name = "geekmagic__assign_views"
    title = "Assign views to a GeekMagic display"
    hints: ClassVar[dict[str, bool]] = {"idempotent": True}
    description = (
        "Set the views a GeekMagic display cycles through, in order. This replaces the "
        "display's list: include the views it already has to keep them."
    )
    parameters = vol.Schema(
        {
            vol.Required("display", description="Display id or name"): str,
            vol.Required("views", description="View ids or names, in order"): [str],
        }
    )

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        entry = _find_display(hass, args["display"])
        view_ids = [_find_view(hass, ref)["id"] for ref in args["views"]]
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, "assigned_views": view_ids}
        )
        return {"display_id": entry.entry_id, "assigned_views": view_ids}


class ShowViewTool(GeekMagicTool):
    """Switch a display to one of its views now."""

    name = "geekmagic__show_view"
    title = "Show a view on a GeekMagic display"
    # Switches what the screen shows; loses nothing
    hints: ClassVar[dict[str, bool]] = {"destructive": False, "idempotent": True}
    description = "Switch a GeekMagic display to one of its assigned views now."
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
        return {"display_id": entry.entry_id, "current_view_id": coordinator.current_view_id}


class RenderViewTool(_ReadOnlyTool):
    """Render a view: a link to the image, and a report of each slot."""

    name = "geekmagic__render_view"
    title = "Render a GeekMagic view"
    description = (
        "Render a GeekMagic view exactly as a display would show it. Returns each slot's "
        "pixel size, its widget and its problems (missing, unavailable or non-numeric "
        "entities, invalid options, template errors, text running past the cell, empty "
        "slots), and image_url: a link "
        "to the 240x240 PNG, valid for 10 minutes, for clients that can fetch URLs."
    )
    parameters = vol.Schema({vol.Required("view", description="View id or name"): str})

    async def _async_run(self, hass: HomeAssistant, args: dict[str, Any]) -> dict[str, Any]:
        view = _find_view(hass, args["view"])
        description = describe_view(hass, view)
        try:
            png, problems = await _async_render_png(hass, view)
        except Exception as err:
            _LOGGER.exception("Error rendering view %s for an LLM", view["id"])
            description["render_error"] = str(err)
            return description
        for entry in description["slots"]:
            known = entry.get("problems", [])
            if new := [p for p in problems.get(entry["slot"], []) if p not in known]:
                entry["problems"] = [*known, *new]
        if (url := _async_publish_render(hass, png)) is not None:
            description["image_url"] = url
        return description


_TOOLS: list[type[GeekMagicTool]] = [
    GetCatalogTool,
    GetViewsTool,
    FindEntitiesTool,
    CreateViewTool,
    DuplicateViewTool,
    UpdateViewTool,
    SetWidgetTool,
    ClearWidgetTool,
    AssignViewsTool,
    ShowViewTool,
    RenderViewTool,
]


# =============================================================================
# Rendered images, served for a few minutes behind a signed URL
# =============================================================================


async def _async_render_png(
    hass: HomeAssistant, view: dict[str, Any]
) -> tuple[bytes, dict[int, list[str]]]:
    """``view`` as the still a device showing it is sent, as a PNG.

    Through the device's own frame pipeline (``frame``), like the panel's
    preview (``websocket.ws_preview_render``). With it, by slot, what the
    widgets could not draw (a template error, a widget that failed).
    """
    await async_engine_ready(hass)
    layout = build_layout(view)
    inputs = FrameInputs(hass, fetch_timeout=PREVIEW_IMAGE_TIMEOUT, quiet=True)
    # Templates render last, in the event loop, with no await before
    # the executor job below.
    await inputs.async_gather(layout_widgets(layout))
    problems: dict[int, list[str]] = {}

    def _render() -> bytes:
        renderer = Renderer()
        states = inputs.widget_states(layout)
        png = renderer.to_png(render_still(renderer, layout, states, problems))
        # What the image shows but nothing raised: text past the cell's sides
        for warning in cell_warnings(layout, states):
            texts = ", ".join(f'"{text}"' for text in warning.items)
            problems.setdefault(warning.slot, []).append(
                f"text runs past the side of the cell: {texts}"
            )
        return png

    return await hass.async_add_executor_job(_render), problems


@callback
def _async_publish_render(hass: HomeAssistant, png: bytes) -> str | None:
    """Keep ``png`` for ``RENDER_TTL`` and return a short link to it.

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
    for token in [t for t, (expires, _) in renders.items() if expires < now]:
        del renders[token]
    while len(renders) >= MAX_RENDERS:
        del renders[next(iter(renders))]
    token = secrets.token_urlsafe(16)
    renders[token] = (now + RENDER_TTL.total_seconds(), png)

    return f"{_base_url(hass)}{RENDER_URL.format(token=token)}"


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

    async def get(self, request: web.Request, token: str) -> web.Response:
        """The PNG, or 404 once it expired."""
        hass = request.app[KEY_HASS]
        render = hass.data.get(DATA_RENDERS, {}).get(token)
        if render is None or render[0] < time.monotonic():
            return web.Response(status=404)
        return web.Response(
            body=render[1], content_type="image/png", headers={"Cache-Control": "no-store"}
        )
