"""The editor's preview says what is wrong with each cell, when it asks."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.components import websocket_api
from homeassistant.setup import async_setup_component

from custom_components.geekmagic import websocket
from custom_components.geekmagic.engine import get_engine
from custom_components.geekmagic.websocket import ws_preview_render

requires_engine = pytest.mark.skipif(get_engine() is None, reason="blitz-py not installed")

LONG_LINE = (
    "<div class='cell'><div style='font-size: 60px; white-space: nowrap'>"
    "{{ state }} in the living room downstairs</div></div>"
)
VIEW: dict[str, Any] = {
    "layout": "grid_2x2",
    "theme": "watchos",
    "widgets": [
        {
            "type": "html",
            "slot": 0,
            "options": {"html": LONG_LINE, "entity_id": "sensor.temp"},
        },
        {"type": "entity", "slot": 1, "entity_id": "sensor.gone"},
        # Doesn't parse: found before rendering and again by the render
        {"type": "html", "slot": 2, "options": {"html": "{{ oops"}},
        {"type": "clock", "slot": 3},
    ],
}


async def _preview(hass, hass_ws_client, **extra: Any) -> dict[str, Any]:
    assert await async_setup_component(hass, "websocket_api", {})
    websocket_api.async_register_command(hass, ws_preview_render)
    client = await hass_ws_client(hass)
    await client.send_json(
        {"id": 1, "type": "geekmagic/preview/render", "view_config": VIEW, **extra}
    )
    msg = await client.receive_json()
    assert msg["success"], msg
    return msg["result"]


@requires_engine
async def test_preview_reports_problems_by_slot_when_asked(hass, hass_ws_client) -> None:
    hass.states.async_set("sensor.temp", "21.5", {"unit_of_measurement": "°C"})
    result = await _preview(hass, hass_ws_client, problems=True)

    assert result["problems"] == [
        {
            "slot": 0,
            "kind": "text_ellipsis",
            "message": 'text doesn\'t fit even at 10px and is cut with "…": '
            '"21.5 in the living room downsta…"',
            "texts": ["21.5 in the living room downsta…"],
        },
        {
            "slot": 1,
            "kind": "entity_missing",
            "message": "sensor.gone does not exist",
            "entity_id": "sensor.gone",
        },
        {
            "slot": 2,
            "kind": "template_error",
            "message": "template syntax error on line 1: unexpected end of template, "
            "expected 'end of print statement'.",
        },
    ]


async def test_preview_checks_nothing_unless_asked(hass, hass_ws_client) -> None:
    """Thumbnails, theme tiles and animations don't ask: they pay for no check."""
    result = await _preview(hass, hass_ws_client)
    assert "problems" not in result


async def test_a_check_that_fails_costs_its_problems_not_the_preview(
    hass, hass_ws_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: Any) -> dict[int, list]:
        raise RuntimeError("boom")

    monkeypatch.setattr(websocket, "view_problems", broken)
    result = await _preview(hass, hass_ws_client, problems=True)
    assert result["image"]
    # What the render found is still there
    kinds = {p["kind"] for p in result["problems"]}
    assert "render" in kinds
    assert "entity_missing" not in kinds
