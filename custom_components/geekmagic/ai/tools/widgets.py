"""Putting a widget in a slot, changing part of one, emptying a slot."""

from __future__ import annotations

from typing import Any, ClassVar

import voluptuous as vol
from homeassistant.core import HomeAssistant

from ...widgets import stored_slot
from ..lookup import async_save_view, find_view
from ..report import async_report
from ..validation import patched_widget, raise_errors, validate_widget, with_widget
from .base import GeekMagicTool

WIDGET_ARGS = (
    '{"slot": 0, "type": "gauge", "entity_id": "sensor.x", "label": "...", "color": '
    '"#rrggbb", "options": {...}}'
)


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
        view = find_view(hass, args["view"])
        widget = validate_widget(hass, view, args["slot"], args)
        await async_save_view(hass, view["id"], widgets=with_widget(view, widget))
        return await async_report(hass, view)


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
        view = find_view(hass, args["view"])
        errors: list[str] = []
        widget = patched_widget(hass, view, args, errors, "")
        raise_errors(errors, "Widget not saved")
        assert widget is not None
        await async_save_view(hass, view["id"], widgets=with_widget(view, widget))
        return await async_report(hass, view)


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
        view = find_view(hass, args["view"])
        widgets = [w for w in view.get("widgets", []) if stored_slot(w) != args["slot"]]
        await async_save_view(hass, view["id"], widgets=widgets)
        return await async_report(hass, view)
