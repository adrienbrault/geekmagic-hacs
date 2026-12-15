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

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er

from ..const import (
    CONF_CUSTOM_SLOTS,
    CONF_ENABLE_ANIMATIONS,
    CONF_SCREEN_CYCLE_INTERVAL,
    DEFAULT_ENABLE_ANIMATIONS,
    DEFAULT_SCREEN_CYCLE_INTERVAL,
    DOMAIN,
    LAYOUT_CUSTOM,
    MAX_IMAGE_SIZE,
)
from ..problems import view_problems
from ..view import apply_view_overrides, build_layout
from ..widgets import stored_slot
from .drafts import Draft
from .lookup import display_name
from .render import SHEET_FRAMES, Rendered, async_publish_render, async_render
from .validation import widget_entity

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from homeassistant.config_entries import ConfigEntry


_LOGGER = logging.getLogger(__name__)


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

    problems = view_problems(view, len(layout.slots), get_state)
    slots = []
    for index, slot in enumerate(layout.slots):
        x1, y1, x2, y2 = slot.rect
        entry: dict[str, Any] = {"slot": index, "size": f"{x2 - x1}x{y2 - y1}"}
        if (config := by_slot.get(index)) is not None:
            entry.update(_slot_summary(config))
        if index in problems:
            entry["problems"] = [problem.message for problem in problems[index]]
        slots.append(entry)

    description: dict[str, Any] = {
        "view_id": view.get("id"),
        "name": view.get("name"),
        "layout": view.get("layout"),
        **(
            {CONF_CUSTOM_SLOTS: view[CONF_CUSTOM_SLOTS]}
            if view.get("layout") == LAYOUT_CUSTOM and view.get(CONF_CUSTOM_SLOTS)
            else {}
        ),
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
    display_entry: ConfigEntry | None = None,
    overrides: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """``describe_view``, plus what the render found and a link to it.

    What every write returns, so one call is one iteration: the agent
    renders after every change anyway. A render that fails leaves the
    report (and the saved change) standing, with ``render_error``.
    """
    get_state = draft.get_state if draft else None
    effective_view = apply_view_overrides(view, overrides) if overrides is not None else view
    description = describe_view(hass, effective_view, get_state)
    if not render:
        return description
    try:
        rendered = await async_render(
            hass,
            view,
            draft,
            sheet_frames,
            display_entry=display_entry,
            overrides=overrides,
        )
    except Exception as err:
        _LOGGER.exception("Error rendering view %s for an LLM", view.get("id"))
        description["render_error"] = f"{type(err).__name__}: {err}"
        return description
    for entry in description["slots"]:
        known = entry.get("problems", [])
        found = [p.message for p in rendered.problems.get(entry["slot"], [])]
        if new := [message for message in found if message not in known]:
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
