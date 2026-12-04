"""``geekmagic__find_entities``: the entities a widget can show."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from ...problems import NUMERIC_WIDGETS, is_numeric
from ...widgets import WIDGET_TYPE_SCHEMAS
from .base import ReadOnlyTool

if TYPE_CHECKING:
    from collections.abc import Callable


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


class FindEntitiesTool(ReadOnlyTool):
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
        numeric = widget_type in NUMERIC_WIDGETS
        words = str(args.get("query", "")).lower().split()
        limit = args.get("limit", 30)
        area_of = _area_names(hass)
        registry = er.async_get(hass)

        # Whole-word hits first: "temp" should rank temperature sensors
        # above an "attempted" backup sensor.
        ranked: list[tuple[int, str, dict[str, Any]]] = []
        for state in hass.states.async_all(domains):
            if numeric and not is_numeric(state):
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
