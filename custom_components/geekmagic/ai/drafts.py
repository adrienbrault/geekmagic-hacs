"""Unsaved changes, and the stand-in values they are tried with.

``geekmagic__render_view`` and ``geekmagic__eval_template`` take the
write tools' own argument shapes, and states, forecasts and histories
that stand in for the real ones, so trying never needs a saved scratch
view.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State, valid_entity_id
from homeassistant.exceptions import HomeAssistantError

from ..frame import FrameInputs
from ..history import Series
from ..widgets import stored_slot
from ..widgets.chart import ChartWidget
from ..widgets.html import HtmlWidget
from .validation import (
    STAND_IN_IDS,
    is_number,
    layout_theme_errors,
    patched_widget,
    raise_errors,
    widget_from_args,
    with_widget,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from ..widgets.base import Widget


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


def stand_in_states(hass: HomeAssistant, raw: Any, errors: list[str]) -> dict[str, State]:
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


def stand_in_forecasts(raw: Any, errors: list[str]) -> dict[str, list[dict[str, Any]]]:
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


def stand_in_histories(raw: Any, errors: list[str]) -> dict[str, tuple[list[float], float | None]]:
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
            if hours is not None and not (is_number(hours) and 0 < hours <= 24):
                errors.append(f"{where}.hours: above 0, up to 24, got {hours!r}")
                continue
        if not isinstance(values, list) or not all(is_number(v) for v in values):
            errors.append(f"{where}: {_HISTORY_SHAPE}")
            continue
        histories[entity_id] = ([float(v) for v in values], None if hours is None else float(hours))
    return histories


def apply_histories(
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


def state_getter(
    hass: HomeAssistant, stand_ins: dict[str, State]
) -> Callable[[str], State | None] | None:
    """``hass.states.get`` with ``stand_ins`` first; None without any."""
    if not stand_ins:
        return None

    def get_state(entity_id: str) -> State | None:
        return stand_ins.get(entity_id) or hass.states.get(entity_id)

    return get_state


@dataclass
class Draft:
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


def _draft_widgets(
    hass: HomeAssistant, view: dict[str, Any], args: dict[str, Any], errors: list[str]
) -> tuple[dict[str, Any], list[str]]:
    """A copy of ``view`` with the layout, theme and widget changes ``args`` give."""
    draft = copy.deepcopy(view)
    changes: list[str] = []
    for key in ("layout", "theme", "custom_slots"):
        if args.get(key) and not errors:
            draft[key] = args[key]
            changes.append(f"{key} updated" if key == "custom_slots" else f"{key} {args[key]}")
    for slot in args.get("clear_slots") or []:
        draft["widgets"] = [w for w in draft.get("widgets", []) if stored_slot(w) != slot]
        changes.append(f"slot {slot} cleared")
    for index, item in enumerate(args.get("set_widgets") or []):
        where = f"set_widgets[{index}]."
        if not isinstance(item, dict):
            errors.append(f"{where[:-1]}: expected a widget, as geekmagic__set_widget takes it")
        elif (widget := widget_from_args(hass, draft, item, errors, where)) is not None:
            draft["widgets"] = with_widget(draft, widget)
            changes.append(f"slot {widget['slot']} set")
    for index, item in enumerate(args.get("edit_widgets") or []):
        where = f"edit_widgets[{index}]."
        if not isinstance(item, dict):
            errors.append(f"{where[:-1]}: expected an edit, as geekmagic__edit_widget takes it")
        elif (widget := patched_widget(hass, draft, item, errors, where)) is not None:
            draft["widgets"] = with_widget(draft, widget)
            changes.append(f"slot {widget['slot']} edited")
    return draft, changes


def make_draft(hass: HomeAssistant, view: dict[str, Any], args: dict[str, Any]) -> Draft:
    """``view`` with the unsaved changes and stand-in values ``args`` give, or raise."""
    errors = layout_theme_errors(
        args.get("layout"), args.get("theme"), custom_slots=args.get("custom_slots")
    )
    # Stand-ins first: a widget may show an entity that only exists as a stand-in
    stand_ins = stand_in_states(hass, args["states"], errors) if "states" in args else {}
    forecasts = stand_in_forecasts(args["forecasts"], errors) if "forecasts" in args else {}
    histories = stand_in_histories(args["histories"], errors) if "histories" in args else {}
    known = STAND_IN_IDS.set(frozenset(stand_ins))
    try:
        draft, changes = _draft_widgets(hass, view, args, errors)
    finally:
        STAND_IN_IDS.reset(known)
    if stand_ins:
        changes.append("stand-in states for " + ", ".join(stand_ins))
    if forecasts:
        changes.append("stand-in forecasts for " + ", ".join(forecasts))
    if histories:
        changes.append("stand-in history for " + ", ".join(histories))
    raise_errors(errors, "Not rendered")
    return Draft(
        draft, changes, state_getter(hass, stand_ins), forecasts or None, histories or None
    )
