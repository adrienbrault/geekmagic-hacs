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
    """Nothing raises when text runs across the bezel or is cut: only the image shows it."""
    big = "<div class='cell'><div style='font-size: 60px; white-space: nowrap'>{}</div></div>"
    no_fit = "<style>:root {{ --text-shrink: none; }}</style>" + big
    view_id = await store.async_create_view(
        name="V",
        layout="grid_2x2",
        widgets=[
            {"type": "html", "slot": 0, "options": {"html": no_fit.format("Partly cloudy")}},
            {"type": "html", "slot": 1, "options": {"html": big.format("Partly cloudy")}},
            {
                "type": "html",
                "slot": 2,
                "options": {"html": big.format("Partly cloudy, windy and cold")},
            },
            {"type": "html", "slot": 3, "options": {"html": big.format("21°")}},
        ],
    )
    result = await call(api, "geekmagic__render_view", view=view_id)
    problems = {s["slot"]: s.get("problems") for s in result["slots"]}
    (overflow,) = problems[0]
    assert re.fullmatch(r'text runs past the side of the cell: "Partly cloudy" by \d+px', overflow)
    assert problems[1] is None  # shrunk to fit: nothing is cut
    assert problems[2] == [
        'text doesn\'t fit even at 10px and is cut with "…": "Partly cloudy, windy and cold"'
    ]
    assert problems[3] is None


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


# A white box sliding across a black cell over its one-second loop
_SLIDE = (
    "<style>@keyframes slide{from{left:0px}to{left:200px}}</style>"
    '<div style="position:relative;width:100%;height:100%;background:#000">'
    '<div style="position:absolute;top:0;width:40px;height:100%;background:#fff;'
    'animation:slide 1s linear infinite"></div></div>'
)


@requires_engine
async def test_the_sheet_shows_distinct_frames_of_the_loop(hass: HomeAssistant) -> None:
    """The sheet is cut from the GIF the device plays, spread over the loop."""
    from io import BytesIO

    from PIL import Image

    from custom_components.geekmagic.ai.render import async_render

    view = {
        "layout": "fullscreen",
        "widgets": [
            {
                "type": "html",
                "slot": 0,
                "options": {"html": _SLIDE, "animate": True, "loop_seconds": 1.0},
            }
        ],
    }
    rendered = await async_render(hass, view, sheet_frames=4)

    assert rendered.gif is not None and rendered.sheet is not None
    assert (rendered.frame_count, rendered.sheet_frames) == (10, 4)
    sheet = Image.open(BytesIO(rendered.sheet)).convert("L")
    assert sheet.size == (4 * 240 + 3 * 4, 240)

    def box_left(k: int) -> int:
        row = [sheet.getpixel((k * 244 + x, 120)) for x in range(240)]
        return next(x for x, value in enumerate(row) if isinstance(value, int) and value > 200)

    # Frames 0, 2, 5 and 7 of the ten: the box further right in each
    lefts = [box_left(k) for k in range(4)]
    assert lefts == sorted(set(lefts)), lefts


def test_gif_frames_restores_the_frames_the_encoder_merged() -> None:
    """Identical consecutive frames become one longer GIF frame; the sheet keeps the time."""
    from io import BytesIO

    from PIL import Image

    from custom_components.geekmagic.ai.render import gif_frames
    from custom_components.geekmagic.renderer import Renderer

    renderer = Renderer()
    red = Image.new("RGB", (480, 480), (220, 0, 0))
    blue = Image.new("RGB", (480, 480), (0, 0, 220))
    gif = renderer.to_gif([red, red, red, blue], fps=10)

    with Image.open(BytesIO(gif)) as image:
        assert image.n_frames == 2  # the three reds were merged
    frames = gif_frames(gif, 10)

    assert len(frames) == 4
    reds = [frame.getchannel("R").getpixel((120, 120)) for frame in frames]
    assert [isinstance(red, int) and red > 150 for red in reds] == [True, True, True, False]
    assert frames[0].size == (renderer.width, renderer.height)
