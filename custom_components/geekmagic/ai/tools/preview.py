"""Trying without saving: rendering a draft, evaluating an html template."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from ...const import CONF_CUSTOM_SLOTS, CONF_VIEW_OVERRIDES, LAYOUT_FULLSCREEN, THEME_WATCHOS
from ...engine_probe import async_engine_ready
from ...frame import FrameInputs
from ...htmldoc import CellContext
from ...problems import widget_problems
from ...runtime import PREVIEW_IMAGE_TIMEOUT, get_store
from ...view import assemble_widget_states, build_layout
from ...widgets.html import HtmlWidget, template_error, template_syntax_error
from ...widgets.state import WidgetState
from ..drafts import (
    apply_histories,
    make_draft,
    stand_in_forecasts,
    stand_in_histories,
    stand_in_states,
    state_getter,
)
from ..lookup import display_name, find_display, find_view
from ..render import SHEET_FRAMES
from ..report import async_report
from ..validation import check_entity, raise_errors, slot_widget, view_slot_count, widget_entity
from .base import ReadOnlyTool
from .widgets import WIDGET_ARGS

# geekmagic__eval_template: pictures elided, output capped
_DATA_URI = re.compile(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+")
MAX_TEMPLATE_OUTPUT = 4000


class RenderViewTool(ReadOnlyTool):
    """Render a view, as saved or with unsaved changes: a report and a link to the image."""

    name = "geekmagic__render_view"
    title = "Render a GeekMagic view"
    description = (
        "Render a GeekMagic view exactly as a display would show it, without saving anything. "
        "Pass display to preview with that display's per-display slot overrides and display.* "
        "context. Try changes before saving them: set_widgets and edit_widgets take what "
        "geekmagic__set_widget and geekmagic__edit_widget take (plus slot), with layout, theme "
        "and clear_slots. Test values: states, forecasts and histories stand in for the real "
        "ones, to see long, negative, unavailable or missing values. Returns each slot's size, "
        "widget and problems, listed only when there are some (missing, unavailable or "
        "non-numeric entities, invalid options, template errors, text running past the cell "
        'or cut with "…", empty slots), and image_url: a link to the 240x240 PNG, valid for '
        "10 minutes, for clients that can fetch URLs. A view with animated widgets also gets "
        "animation: its loop, frames_url (frames across the loop in one image), gif_url, and "
        "whether the GIF fits the display's upload."
    )
    parameters = vol.Schema(
        {
            vol.Required("view", description="View id or name"): str,
            vol.Optional(
                "display",
                description="Display id or name, to preview with its per-display slot overrides "
                "and display.* template context",
            ): str,
            vol.Optional("layout", description="Unsaved layout id"): str,
            vol.Optional(
                "custom_slots",
                description="For layout='custom': list of normalized [x, y, w, h] rects in 0..1",
            ): list,
            vol.Optional("theme", description="Unsaved theme id"): str,
            vol.Optional("set_widgets", description=f"Unsaved widgets: [{WIDGET_ARGS}, ...]"): [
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
        view = find_view(hass, args["view"])
        display_entry = find_display(hass, args["display"]) if "display" in args else None
        overrides = None
        if display_entry is not None:
            raw_overrides = display_entry.options.get(CONF_VIEW_OVERRIDES)
            if isinstance(raw_overrides, dict):
                overrides = raw_overrides.get(view["id"])
        draft = make_draft(hass, view, args)
        report = await async_report(
            hass,
            draft.view,
            draft=draft,
            sheet_frames=args.get("frames", SHEET_FRAMES),
            display_entry=display_entry,
            overrides=overrides,
        )
        if display_entry is not None:
            report["display"] = display_name(hass, display_entry)
        if note := draft.note():
            report["draft"] = note
        return report


class EvalTemplateTool(ReadOnlyTool):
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
        stand_ins = stand_in_states(hass, args["states"], errors) if "states" in args else {}
        forecasts = stand_in_forecasts(args["forecasts"], errors) if "forecasts" in args else {}
        histories = stand_in_histories(args["histories"], errors) if "histories" in args else {}
        cell = {"layout": LAYOUT_FULLSCREEN, "theme": THEME_WATCHOS}
        slot = 0
        saved: dict[str, Any] = {}
        if ref := args.get("view"):
            view = find_view(hass, ref)
            cell = {"layout": view.get("layout"), "theme": view.get("theme")}
            if CONF_CUSTOM_SLOTS in view:
                cell[CONF_CUSTOM_SLOTS] = view[CONF_CUSTOM_SLOTS]
            count = view_slot_count(view)
            if not isinstance(args.get("slot"), int) or not 0 <= args["slot"] < count:
                errors.append(f"slot: which slot of {view.get('name')} to run in, 0 to {count - 1}")
            else:
                slot = args["slot"]
                found = slot_widget(view, slot) or {}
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
            check_entity(hass, entity_id, "entity_id", errors)
        raise_errors(errors, "Not evaluated")
        assert isinstance(template, str)
        if syntax := template_syntax_error(template):
            return {"output": "", "problems": [syntax]}

        config = {
            "type": "html",
            "slot": slot,
            "options": {"html": template} | ({"entity_id": entity_id} if entity_id else {}),
        }
        store = get_store(hass)
        layout = build_layout(
            {**cell, "widgets": [config]}, font_settings=store.font_settings if store else None
        )
        widget = layout.slots[slot].widget
        assert isinstance(widget, HtmlWidget)
        get_state = state_getter(hass, stand_ins) or hass.states.get
        problems = [problem.message for problem in widget_problems(config, widget, get_state)]

        await async_engine_ready(hass)
        inputs = FrameInputs(hass, fetch_timeout=PREVIEW_IMAGE_TIMEOUT, quiet=True)
        await inputs.async_gather([widget])
        inputs.weather_forecasts.update(forecasts)
        apply_histories(inputs, [widget], histories)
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
