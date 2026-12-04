"""The render: what the image shows but nothing raised, and its link."""

from __future__ import annotations

import re
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.geekmagic.ai import async_setup_render_view
from custom_components.geekmagic.ai.render import DATA_RENDERS
from custom_components.geekmagic.store import GeekMagicStore
from custom_components.geekmagic.widgets.clock import ClockWidget

from .conftest import Agent, call, needs_core_api, requires_engine


@requires_engine
async def test_render_reports_text_past_the_cell(api: Agent, store: GeekMagicStore) -> None:
    """Nothing raises when text runs across the bezel: only the image shows it."""
    big = "<div class='cell'><div style='font-size: 60px; white-space: nowrap'>{}</div></div>"
    view_id = await store.async_create_view(
        name="V",
        layout="grid_2x2",
        widgets=[
            {"type": "html", "slot": 0, "options": {"html": big.format("Partly cloudy")}},
            {"type": "html", "slot": 1, "options": {"html": big.format("21°")}},
        ],
    )
    result = await call(api, "geekmagic__render_view", view=view_id)
    problems = {s["slot"]: s.get("problems") for s in result["slots"]}
    (overflow,) = problems[0]
    assert re.fullmatch(r'text runs past the side of the cell: "Partly cloudy" by \d+px', overflow)
    assert problems[1] is None


async def test_render_reports_a_widget_that_failed(
    api: Agent, store: GeekMagicStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*_: Any) -> str:
        raise RuntimeError("boom")

    monkeypatch.setattr(ClockWidget, "render_html", boom)
    view_id = await store.async_create_view(
        name="V", layout="fullscreen", widgets=[{"type": "clock", "slot": 0}]
    )
    result = await call(api, "geekmagic__render_view", view=view_id)
    assert result["slots"][0]["problems"] == ["the widget failed to render: RuntimeError: boom"]


@needs_core_api
async def test_render_links_to_the_png(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore, hass_client_no_auth
) -> None:
    """The link serves the PNG without a login, for a while; a made-up one is 404."""
    assert await async_setup_component(hass, "http", {})
    async_setup_render_view(hass)  # registers the view, now that there is HTTP
    client = await hass_client_no_auth()
    view_id = await store.async_create_view(
        name="V", layout="fullscreen", widgets=[{"type": "clock", "slot": 0}]
    )
    result = await call(api, "geekmagic__render_view", view=view_id)
    url = result["image_url"]
    path = url[url.index("/api/") :]
    assert re.fullmatch(r"/api/geekmagic/render/[\w-]{22}\.png", path), path

    response = await client.get(path)
    assert response.status == 200
    assert response.content_type == "image/png"
    assert (await response.read()).startswith(b"\x89PNG")

    assert (await client.get("/api/geekmagic/render/guessed.png")).status == 404

    hass.data[DATA_RENDERS].clear()
    assert (await client.get(path)).status == 404
