"""``geekmagic__get_catalog``: layouts, themes and widget types, with every option."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from ...const import LAYOUT_CUSTOM, LAYOUT_NAMES, LAYOUT_SLOT_COUNTS, THEME_OPTIONS
from ...layouts.custom import MAX_CUSTOM_SLOTS
from ...problems import NUMERIC_WIDGETS
from ...view import build_layout
from ...widgets import WIDGET_TYPE_SCHEMAS
from ...widgets.html import TEMPLATE_REFERENCE
from ..validation import ITEM_FIELDS, entity_in_options
from .base import ReadOnlyTool


def _layout_slots(layout_id: str) -> list[list[int]]:
    """Each slot's ``[x, y, w, h]`` on the 240x240 screen, in px from the top-left corner."""
    layout = build_layout({"layout": layout_id, "widgets": [{"type": "text"}]})
    return [[x1, y1, x2 - x1, y2 - y1] for x1, y1, x2, y2 in (slot.rect for slot in layout.slots)]


def _catalog_option(spec: dict[str, Any]) -> dict[str, Any]:
    """An option as the catalog lists it: only what tells an agent something."""
    option = {
        k: v
        for k, v in spec.items()
        if k not in ("placeholder", "label") and v is not None and v != ""
    }
    option["label"] = spec.get("label")
    if spec["type"] in ITEM_FIELDS:
        option["row_fields"] = ITEM_FIELDS[spec["type"]]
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


class GetCatalogTool(ReadOnlyTool):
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
            in_options = entity_in_options(widget_type)
            entry: dict[str, Any] = {"description": schema.get("description")}
            if schema.get("needs_entity"):
                entry["needs_entity"] = True
            if domains := schema.get("entity_domains"):
                entry["entity_domains"] = domains
            if widget_type in NUMERIC_WIDGETS:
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
        layouts: dict[str, Any] = {
            layout_id: {
                "name": LAYOUT_NAMES.get(layout_id, layout_id),
                "slots": _layout_slots(layout_id),
            }
            for layout_id in LAYOUT_SLOT_COUNTS
        }
        layouts[LAYOUT_CUSTOM] = {
            "name": LAYOUT_NAMES.get(LAYOUT_CUSTOM, "Custom"),
            "description": (
                f"Custom grid defined by custom_slots: list of 1..{MAX_CUSTOM_SLOTS} normalized "
                "[x, y, w, h] rects in 0..1 (non-overlapping, theme padding/gaps applied)."
            ),
        }
        return {
            "layouts": layouts,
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
