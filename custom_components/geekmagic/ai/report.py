"""What a model reads instead of the screen.

Tool results are text, so every write returns a report: each slot's
size, widget and problems (what is known before rendering, then what
the render found), a link to the image, and an animated view's loop and
whether displays play it. Also a display's settings, as tools list them.
"""

from __future__ import annotations

import logging
import math
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er

from ..const import (
    CONF_ENABLE_ANIMATIONS,
    CONF_SCREEN_CYCLE_INTERVAL,
    DEFAULT_ENABLE_ANIMATIONS,
    DEFAULT_SCREEN_CYCLE_INTERVAL,
    DOMAIN,
    MAX_IMAGE_SIZE,
)
from ..view import build_layout
from ..widgets import WIDGET_TYPE_SCHEMAS, build_widget, stored_slot
from ..widgets.base import BrokenWidget
from ..widgets.html import template_problems
from .drafts import Draft
from .lookup import display_name
from .render import SHEET_FRAMES, Rendered, async_publish_render, async_render
from .validation import is_number, widget_entity

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.config_entries import ConfigEntry

    from ..widgets.base import Widget


_LOGGER = logging.getLogger(__name__)


# Widgets that draw their entity's state as a number: on "off" they show no value
NUMERIC_WIDGETS = frozenset({"gauge", "candlestick", "progress"})


def _as_number(value: Any) -> float | None:
    if is_number(value):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def is_numeric(state: State) -> bool:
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
            if not is_number(value):
                problems.append(f"options.{key}: {value!r} is not a number")
            elif not spec.get("min", value) <= value <= spec.get("max", value):
                problems.append(
                    f"options.{key}: {value!r} is outside {spec.get('min')} to {spec.get('max')}"
                )
    return problems


def widget_problems(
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
            widget_type in NUMERIC_WIDGETS
            and entity_id == config.get("entity_id")
            and not is_numeric(state)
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
                problems.extend(widget_problems(config, widget, get_state))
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


async def async_report(
    hass: HomeAssistant,
    view: dict[str, Any],
    *,
    render: bool = True,
    draft: Draft | None = None,
    sheet_frames: int = SHEET_FRAMES,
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
        rendered = await async_render(hass, view, draft, sheet_frames)
    except Exception as err:
        _LOGGER.exception("Error rendering view %s for an LLM", view.get("id"))
        description["render_error"] = f"{type(err).__name__}: {err}"
        return description
    for entry in description["slots"]:
        known = entry.get("problems", [])
        if new := [p for p in rendered.problems.get(entry["slot"], []) if p not in known]:
            entry["problems"] = [*known, *new]
    if (url := async_publish_render(hass, rendered.png)) is not None:
        description["image_url"] = url
    if rendered.animated:
        description["animation"] = _animation_report(hass, rendered, view.get("id"))
    return description


def animations_switch(hass: HomeAssistant, entry: ConfigEntry) -> str | None:
    """The entity id of a display's Animations switch."""
    return er.async_get(hass).async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_animations")


def _animation_report(
    hass: HomeAssistant, rendered: Rendered, view_id: str | None = None
) -> dict[str, Any]:
    """An animated view's loop: its frames to look at, and whether displays play it."""
    report: dict[str, Any] = {"loop_seconds": rendered.loop_seconds, "fps": rendered.fps}
    displays = {}
    for entry in hass.config_entries.async_entries(DOMAIN):
        if view_id is None or view_id not in entry.options.get("assigned_views", []):
            continue
        if entry.options.get(CONF_ENABLE_ANIMATIONS, DEFAULT_ENABLE_ANIMATIONS):
            displays[display_name(hass, entry)] = "plays it"
        else:
            switch = animations_switch(hass, entry) or "its Animations switch"
            displays[display_name(hass, entry)] = f"shows its first frame: {switch} is off"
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
        if url := async_publish_render(hass, rendered.sheet):
            report["frames_url"] = url
    if url := async_publish_render(hass, rendered.gif, "gif"):
        report["gif_url"] = url
    return report


def display_settings(options: Any) -> dict[str, Any]:
    """How a display moves between its views, and whether it plays animations."""
    return {
        # 0: it stays on a view until something else is shown
        "cycle_seconds": options.get(CONF_SCREEN_CYCLE_INTERVAL, DEFAULT_SCREEN_CYCLE_INTERVAL),
        "animations": bool(options.get(CONF_ENABLE_ANIMATIONS, DEFAULT_ENABLE_ANIMATIONS)),
    }
