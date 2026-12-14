"""Fast contract tests catching drift between core features and AI/MCP tools.

When a new layout, theme, widget type, or persisted view-store field is added to
the integration, these tests fail immediately unless the AI/MCP layer supports it.
"""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.geekmagic.ai.tools.preview import RenderViewTool
from custom_components.geekmagic.ai.tools.views import CreateViewTool, UpdateViewTool
from custom_components.geekmagic.ai.validation import layout_theme_errors
from custom_components.geekmagic.const import (
    LAYOUT_CUSTOM,
    LAYOUT_SLOT_COUNTS,
    THEME_OPTIONS,
)
from custom_components.geekmagic.store import GeekMagicStore
from custom_components.geekmagic.view import LAYOUT_CLASSES
from custom_components.geekmagic.widgets import WIDGET_CLASSES, WIDGET_TYPE_SCHEMAS

from .conftest import Agent, call

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


def _schema_keys(schema: object) -> set[str]:
    raw = getattr(schema, "schema", {})
    return {str(getattr(k, "schema", k)) for k in raw}


async def test_view_store_fields_are_exposed_by_mcp_tools() -> None:
    """Every persisted view config field in ViewStore must be supported by MCP view tools."""
    store_params = {
        name
        for name in inspect.signature(GeekMagicStore.async_create_view).parameters
        if name not in ("self", "name", "widgets")
    }
    assert store_params <= _schema_keys(CreateViewTool.parameters)
    assert store_params <= _schema_keys(UpdateViewTool.parameters)
    assert store_params <= _schema_keys(RenderViewTool.parameters)


async def test_all_layouts_themes_and_widgets_supported_by_mcp(api: Agent) -> None:
    """Every layout, theme, and widget type in core must be accepted and advertised by MCP."""
    catalog = await call(api, "geekmagic__get_catalog")
    all_layouts = set(LAYOUT_CLASSES) | set(LAYOUT_SLOT_COUNTS) | {LAYOUT_CUSTOM}
    assert all_layouts <= set(catalog["layouts"])
    for layout_id in all_layouts:
        assert layout_theme_errors(layout_id, None) == [], f"MCP rejects layout {layout_id!r}"

    assert set(THEME_OPTIONS) == set(catalog["themes"])
    for theme_id in THEME_OPTIONS:
        assert layout_theme_errors(None, theme_id) == [], f"MCP rejects theme {theme_id!r}"

    legacy_hidden_widgets = {"attribute_list", "icon"}
    assert (set(WIDGET_CLASSES) - legacy_hidden_widgets) <= set(WIDGET_TYPE_SCHEMAS)
    assert set(WIDGET_TYPE_SCHEMAS) == set(catalog["widget_types"])


async def test_custom_layout_end_to_end_via_mcp(hass: HomeAssistant, api: Agent) -> None:
    """MCP tools can create, edit (>4 slots), preview, eval_template, and update custom layouts."""
    five_slots = [
        [0.0, 0.0, 0.5, 1.0],
        [0.5, 0.0, 0.5, 0.25],
        [0.5, 0.25, 0.5, 0.25],
        [0.5, 0.5, 0.5, 0.25],
        [0.5, 0.75, 0.5, 0.25],
    ]
    created = await call(
        api,
        "geekmagic__create_view",
        name="Custom MCP",
        layout=LAYOUT_CUSTOM,
        custom_slots=five_slots,
        widgets=[
            {"slot": 0, "type": "clock"},
            {"slot": 4, "type": "text", "options": {"text": "Bottom"}},
        ],
    )
    assert created["layout"] == LAYOUT_CUSTOM
    assert created["custom_slots"] == five_slots
    assert len(created["slots"]) == 5

    # Editing slot 4 (beyond default 4-slot count) succeeds on a 5-slot custom view.
    edited = await call(
        api,
        "geekmagic__set_widget",
        view="Custom MCP",
        slot=4,
        type="text",
        options={"text": "Updated"},
    )
    assert len(edited["slots"]) == 5

    # Previewing a draft with updated custom_slots reflects the new slot count.
    two_slots = [[0.0, 0.0, 0.5, 1.0], [0.5, 0.0, 0.5, 1.0]]
    rendered = await call(
        api,
        "geekmagic__render_view",
        view="Custom MCP",
        layout=LAYOUT_CUSTOM,
        custom_slots=two_slots,
    )
    assert len(rendered["slots"]) == 2
    assert rendered["custom_slots"] == two_slots

    # eval_template works against slot 4 of the saved 5-slot custom layout.
    evaluated = await call(
        api,
        "geekmagic__eval_template",
        view="Custom MCP",
        slot=4,
        template="<div>ok</div>",
    )
    assert evaluated["output"] == "<div>ok</div>"

    # update_view persists new custom_slots cleanly.
    updated = await call(
        api,
        "geekmagic__update_view",
        view="Custom MCP",
        layout=LAYOUT_CUSTOM,
        custom_slots=two_slots,
    )
    assert updated["custom_slots"] == two_slots
    assert len(updated["slots"]) == 2

    # Invalid custom_slots are rejected cleanly with a descriptive error.
    with pytest.raises(HomeAssistantError, match="custom_slots"):
        await call(
            api,
            "geekmagic__create_view",
            name="Bad Custom",
            layout=LAYOUT_CUSTOM,
            custom_slots=[[0.8, 0.0, 0.5, 1.0]],
        )


async def test_widescreen_480x272_render_via_mcp(api: Agent) -> None:
    """MCP render_view supports SmallTV-Max 480x272 dimensions and reports widescreen slot sizes."""
    await call(
        api,
        "geekmagic__create_view",
        name="Max Wide",
        layout=LAYOUT_CUSTOM,
        custom_slots=[[0.0, 0.0, 0.5, 1.0], [0.5, 0.0, 0.5, 1.0]],
        widgets=[{"slot": 0, "type": "clock"}],
    )
    rendered = await call(
        api,
        "geekmagic__render_view",
        view="Max Wide",
        width=480,
        height=272,
    )
    assert len(rendered["slots"]) == 2
    w0, h0 = (int(v) for v in rendered["slots"][0]["size"].split("x"))
    assert w0 > 200
    assert h0 > 240
