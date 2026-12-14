"""Checking a write before anything is saved.

Widgets are checked against their ``SCHEMA``s (colours, entities, option
values and rows, html templates), layouts and themes against the known
ones. Every error says what was wrong and what is accepted, so a model
can correct itself. Also where a stored widget keeps its entity, and a
view's widgets with one put in its slot.
"""

from __future__ import annotations

import copy
import re
from contextvars import ContextVar
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from ..const import (
    CONF_CUSTOM_SLOTS,
    LAYOUT_CUSTOM,
    LAYOUT_GRID_2X2,
    LAYOUT_SLOT_COUNTS,
    THEME_OPTIONS,
)
from ..layouts.custom import MAX_CUSTOM_SLOTS, normalize_custom_slots
from ..problems import is_number
from ..widgets import WIDGET_CLASSES, WIDGET_TYPE_SCHEMAS, stored_slot
from ..widgets.html import template_syntax_error

_HEX_COLOR = re.compile(r"^#?([0-9a-fA-F]{6})$")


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


# Entity ids a draft stands in for (``drafts.make_draft``): they need not exist,
# as their state is given. Per tool call, so parallel calls don't see each other's.
STAND_IN_IDS: ContextVar[frozenset[str]] = ContextVar("geekmagic_stand_in_ids", default=frozenset())


def options_arg(args: dict[str, Any], where: str, errors: list[str]) -> dict[str, Any]:
    """The ``options`` a write gives, or ``{}`` with an error when it isn't an object."""
    raw = args.get("options")
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        errors.append(
            f"{where}options: expected an object of option values, got "
            f"{type(raw).__name__} (send the object itself, not as a string)"
        )
        return {}
    return dict(raw)


def check_entity(
    hass: HomeAssistant,
    entity_id: Any,
    where: str,
    errors: list[str],
    domains: list[str] | None = None,
) -> None:
    if not isinstance(entity_id, str) or not entity_id:
        errors.append(f"{where}: an entity id is required")
        return
    if hass.states.get(entity_id) is None and entity_id not in STAND_IN_IDS.get():
        errors.append(
            f"{where}: entity {entity_id} does not exist (find ids with geekmagic__find_entities)"
        )
        return
    if domains and entity_id.split(".", 1)[0] not in domains:
        errors.append(f"{where}: {entity_id} must be one of the domains {', '.join(domains)}")


ITEM_FIELDS: dict[str, dict[str, str]] = {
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
        if not is_number(value):
            errors.append(f"{where}: expected a number, got {value!r}")
    elif spec_type == "color":
        return _rgb(value, where, errors)
    elif spec_type == "icon":
        if not isinstance(value, str) or not value.startswith("mdi:"):
            errors.append(f'{where}: expected a Material Design icon like "mdi:lightbulb"')
    elif spec_type == "entity":
        check_entity(hass, value, where, errors)
    elif spec_type in ITEM_FIELDS:
        return _check_rows(hass, spec_type, value, where, errors)
    elif not isinstance(value, str):  # text, textarea, timezone, select (checked by caller)
        errors.append(f"{where}: expected a string, got {value!r}")
    return value


def _check_rows(
    hass: HomeAssistant, spec_type: str, value: Any, where: str, errors: list[str]
) -> Any:
    fields = ITEM_FIELDS[spec_type]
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


def entity_in_options(widget_type: Any) -> bool:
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
        entity_in_options(config.get("type"))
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
        and is_number(value)
        and (value < spec.get("min", value) or value > spec.get("max", value))
    ):
        errors.append(f"{where}: between {spec.get('min')} and {spec.get('max')}")
    return value


def widget_from_args(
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
    slots = view_slot_count(view)
    if not isinstance(slot, int) or isinstance(slot, bool) or not 0 <= slot < slots:
        errors.append(f"{where}slot: layout {layout_id} has slots 0 to {slots - 1}")

    widget: dict[str, Any] = {"type": widget_type, "slot": slot}
    raw_options = options_arg(args, where, errors)
    entity_id = args.get("entity_id")
    in_options = entity_in_options(widget_type)
    if in_options and (option_entity := raw_options.pop("entity_id", None)):
        if entity_id and entity_id != option_entity:
            errors.append(
                f"{where}entity_id: {entity_id} and options.entity_id {option_entity} differ: "
                "give the entity once, as entity_id"
            )
        entity_id = entity_id or option_entity
    if entity_id:
        domains = None if in_options else schema.get("entity_domains")
        check_entity(hass, entity_id, f"{where}entity_id", errors, domains)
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
    widget = widget_from_args(hass, view, {**args, "slot": slot}, errors, "")
    if errors or widget is None:
        raise HomeAssistantError("Widget not saved:\n- " + "\n- ".join(errors))
    return widget


def view_slot_count(view: dict[str, Any]) -> int:
    """Number of slots in ``view``, supporting both preset and custom layouts."""
    layout_id = view.get("layout", LAYOUT_GRID_2X2)
    if layout_id == LAYOUT_CUSTOM:
        return len(normalize_custom_slots(view.get(CONF_CUSTOM_SLOTS)))
    return LAYOUT_SLOT_COUNTS.get(str(layout_id), 4)


def validate_custom_slots(raw: Any, where: str, errors: list[str]) -> list[list[float]] | None:
    """Validate normalized ``[[x, y, w, h], ...]`` custom_slots into ``errors``."""
    if not isinstance(raw, list) or not raw:
        errors.append(f"{where}custom_slots: expected a non-empty list of [x, y, w, h] rects")
        return None
    if len(raw) > MAX_CUSTOM_SLOTS:
        errors.append(f"{where}custom_slots: at most {MAX_CUSTOM_SLOTS} slots (got {len(raw)})")
        return None
    cleaned: list[list[float]] = []
    for idx, item in enumerate(raw):
        if not isinstance(item, (list, tuple)) or len(item) != 4:
            errors.append(f"{where}custom_slots[{idx}]: expected [x, y, w, h]")
            continue
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in item):
            errors.append(f"{where}custom_slots[{idx}]: coordinates must be numbers")
            continue
        x, y, w, h = (float(item[0]), float(item[1]), float(item[2]), float(item[3]))
        if not (0.0 <= x < 1.0 and 0.0 <= y < 1.0 and w > 0.0 and h > 0.0):
            errors.append(f"{where}custom_slots[{idx}]: need 0 <= x,y < 1 and w,h > 0")
            continue
        if x + w > 1.0 + 1e-6 or y + h > 1.0 + 1e-6:
            errors.append(f"{where}custom_slots[{idx}]: rect extends past 1.0")
            continue
        cleaned.append([x, y, min(w, 1.0 - x), min(h, 1.0 - y)])
    return cleaned if not errors else None


def layout_theme_errors(
    layout: Any, theme: Any, where: str = "", *, custom_slots: Any = None
) -> list[str]:
    errors: list[str] = []
    valid_layouts = (*LAYOUT_SLOT_COUNTS, LAYOUT_CUSTOM)
    if layout is not None and layout not in valid_layouts:
        errors.append(f"{where}layout: one of {', '.join(valid_layouts)}")
    if theme is not None and theme not in THEME_OPTIONS:
        errors.append(f"{where}theme: one of {', '.join(THEME_OPTIONS)}")
    if custom_slots is not None:
        validate_custom_slots(custom_slots, where, errors)
    return errors


def raise_errors(errors: list[str], what: str = "Not saved") -> None:
    if errors:
        raise HomeAssistantError(f"{what}:\n- " + "\n- ".join(errors))


def slot_widget(view: dict[str, Any], slot: Any) -> dict[str, Any] | None:
    return next((w for w in view.get("widgets", []) if stored_slot(w) == slot), None)


def with_widget(view: dict[str, Any], widget: dict[str, Any]) -> list[dict[str, Any]]:
    """``view``'s widgets with ``widget`` in its slot, replacing what was there."""
    widgets = [w for w in view.get("widgets", []) if stored_slot(w) != widget["slot"]]
    widgets.append(widget)
    widgets.sort(key=lambda w: stored_slot(w) or 0)
    return widgets


_MISSING = object()


def patched_widget(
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
    current = slot_widget(view, slot)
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
    patch = options_arg(args, where, errors)
    in_options = entity_in_options(widget_type)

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
            check_entity(hass, entity, f"{where}entity_id", errors, domains)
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
