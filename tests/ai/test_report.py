"""The report a model reads instead of the screen."""

from __future__ import annotations

import json

import pytest
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.geekmagic.ai.render import Rendered
from custom_components.geekmagic.ai.report import _animation_report
from custom_components.geekmagic.const import DOMAIN
from custom_components.geekmagic.store import GeekMagicStore
from custom_components.geekmagic.websocket import ws_preview_render

from .conftest import ANIMATED, TEMPLATE, Agent, call, html_view, requires_engine


async def test_render_reports_problems(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore
) -> None:
    view_id = await store.async_create_view(
        name="V",
        layout="grid_2x2",
        widgets=[
            {"type": "entity", "slot": 0, "entity_id": "sensor.gone"},
            {"type": "entity", "slot": 1, "entity_id": "sensor.broken"},
            {"type": "entity", "slot": 2, "entity_id": "sensor.temp"},
        ],
    )
    result = await call(api, "geekmagic__render_view", view=view_id)
    problems = {s["slot"]: s.get("problems") for s in result["slots"]}
    assert problems == {
        0: ["sensor.gone does not exist"],
        1: ["sensor.broken is unavailable"],
        2: None,
        3: ["empty"],
    }
    assert "render_error" not in result


async def test_report_flags_stored_options_a_widget_cannot_use(
    api: Agent, store: GeekMagicStore
) -> None:
    """Saved before (by hand, an older panel, a bootstrap): only what can't take effect."""
    view_id = await store.async_create_view(
        name="V",
        layout="grid_2x2",
        widgets=[
            {
                "type": "candlestick",
                "slot": 0,
                "entity_id": "sensor.temp",
                "options": {"candle_interval": "5 minutes", "candle_count": 12},
            },
            {
                "type": "gauge",
                "slot": 1,
                "entity_id": "binary_sensor.door",
                "options": {"stale": 1, "style": ""},
            },
            # Older row shapes the widget still reads
            {
                "type": "status_list",
                "slot": 2,
                "options": {"entities": ["light.kitchen", ["sensor.temp", "Room"]]},
            },
            {"type": "gauge", "slot": 3, "entity_id": "sensor.temp", "options": {"max": "40"}},
        ],
    )
    result = await call(api, "geekmagic__render_view", view=view_id)
    problems = {s["slot"]: s.get("problems") for s in result["slots"]}
    assert problems == {
        0: ["options.candle_interval: '5 minutes' is not one of ['1 hour', '4 hours', '1 day']"],
        1: [
            "options.stale: not an option of gauge",
            "binary_sensor.door is 'off', not a number: a gauge shows no value",
        ],
        2: None,
        # The gauge fails on it, and the render says so
        3: [
            "options.max: '40' is not a number",
            "the widget failed to render: TypeError: "
            "unsupported operand type(s) for -: 'str' and 'int'",
        ],
    }


async def test_html_templates_are_checked(api: Agent, store: GeekMagicStore) -> None:
    """Before the render (syntax, unknown names) and by it (what broke)."""
    view_id = await store.async_create_view(name="V", layout="grid_2x2")
    with pytest.raises(HomeAssistantError, match=r"options\.html: template syntax error on line 1"):
        await call(
            api, "geekmagic__set_widget", view=view_id, slot=0, type="html",
            options={"html": "{{ oops"},
        )  # fmt: skip

    # Home Assistant's template extensions, and guessed names, don't exist here
    broken = "{% if is_number(states('sensor.temp')) %}{{ value }}{% endif %}"
    result = await call(
        api, "geekmagic__set_widget", view=view_id, slot=0, type="html", options={"html": broken}
    )
    unknown = (
        "the template uses names that don't exist here: is_number, value "
        "(see the html widget's template reference in the catalog)"
    )
    # The write renders: what the template does to the cell comes with it
    assert result["slots"][0]["problems"] == [
        unknown,
        "template error: UndefinedError: 'is_number' is undefined",
    ]
    # Names the template sets itself are its own, even in a branch
    own = "{% if unit %}{% set hi = 1 %}{% endif %}{% for d in [1] %}{{ d }}{% endfor %}{{ hi }}"
    result = await call(
        api, "geekmagic__set_widget", view=view_id, slot=1, type="html", options={"html": own}
    )
    assert "problems" not in result["slots"][1]

    working = (
        "{% set t = states('sensor.temp') | float(0) %}"
        "<div class='cell'><div class='t-hero'>{{ t }}{{ unit }}</div>"
        "{{ sparkline(history('sensor.temp'), 'accent') }}"
        "{% for d in forecast('weather.home') %}{{ d.day }}{% endfor %}</div>"
    )
    await call(
        api, "geekmagic__set_widget", view=view_id, slot=1, type="html", options={"html": working}
    )
    await store.async_update_view(
        view_id,
        widgets=[*store.views[view_id]["widgets"], {"type": "html", "slot": 2, "options": {}}],
    )
    result = await call(api, "geekmagic__render_view", view=view_id)
    problems = {s["slot"]: s.get("problems") for s in result["slots"]}
    assert problems == {
        0: [unknown, "template error: UndefinedError: 'is_number' is undefined"],
        1: None,
        2: ["options.html is empty: the cell says No HTML configured"],
        3: ["empty"],
    }


async def test_the_panel_preview_reports_what_agents_read(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore, hass_ws_client
) -> None:
    """One collector (problems.py): the editor's warnings are the agents' problems."""
    long_line = (
        "<div class='cell'><div style='font-size: 60px; white-space: nowrap'>"
        "{{ name }} is {{ state }} right now</div></div>"
    )
    view_id = await store.async_create_view(
        name="V",
        layout="grid_2x3",
        widgets=[
            {"type": "entity", "slot": 0, "entity_id": "sensor.gone"},
            {"type": "gauge", "slot": 1, "entity_id": "binary_sensor.door"},
            {"type": "html", "slot": 2, "options": {"html": "{{ oops"}},
            {"type": "html", "slot": 3, "options": {"html": long_line, "entity_id": "sensor.temp"}},
            {"type": "gauge", "slot": 4, "entity_id": "sensor.temp", "options": {"max": "40"}},
        ],
    )
    report = await call(api, "geekmagic__render_view", view=view_id)
    agents = {s["slot"]: s["problems"] for s in report["slots"] if s.get("problems")}

    assert await async_setup_component(hass, "websocket_api", {})
    websocket_api.async_register_command(hass, ws_preview_render)
    client = await hass_ws_client(hass)
    await client.send_json(
        {
            "id": 1,
            "type": "geekmagic/preview/render",
            "view_config": store.views[view_id],
            "problems": True,
        }
    )
    msg = await client.receive_json()
    assert msg["success"], msg
    panel: dict[int, list[str]] = {}
    for problem in msg["result"]["problems"]:
        panel.setdefault(problem["slot"], []).append(problem["message"])

    assert panel == agents
    assert set(agents) == {0, 1, 2, 3, 4, 5}  # slot 5 is empty


async def test_reports_never_echo_a_template(api: Agent, store: GeekMagicStore) -> None:
    view_id = await store.async_create_view(name="V", layout="fullscreen")
    result = await call(
        api, "geekmagic__set_widget", view=view_id, slot=0, type="html",
        entity_id="sensor.temp", options={"html": TEMPLATE},
    )  # fmt: skip
    assert TEMPLATE not in json.dumps(result)
    assert result["slots"][0] == {
        "slot": 0,
        "size": result["slots"][0]["size"],
        "type": "html",
        "entity_id": "sensor.temp",
        "html_chars": len(TEMPLATE),
    }
    # The list is compact too; one view reads in full
    listing = await call(api, "geekmagic__get_views")
    assert TEMPLATE not in json.dumps(listing)
    assert listing["views"][0]["widgets"] == [
        {"slot": 0, "type": "html", "entity_id": "sensor.temp"}
    ]
    full = await call(api, "geekmagic__get_views", view=view_id)
    assert full["view"]["widgets"][0]["options"]["html"] == TEMPLATE
    assert full["assigned_to"] == []


@requires_engine
async def test_animated_view_reports_its_loop(api: Agent, store: GeekMagicStore) -> None:
    """Frames to look at, and whether a display can play the GIF."""
    still = await html_view(store, ANIMATED)
    report = await call(api, "geekmagic__render_view", view=still)
    assert "animation" not in report
    assert report["slots"][0]["problems"] == [
        "the template has @keyframes but options.animate is off: it shows a still"
    ]

    view_id = await html_view(store, ANIMATED, animate=True)
    report = await call(api, "geekmagic__render_view", view=view_id)
    assert "problems" not in report["slots"][0]
    animation = report["animation"]
    assert animation["loop_seconds"] == 1.6
    assert animation["fps"] == 10
    assert 0 < animation["gif_kb"] <= animation["max_kb"] == 400
    assert "problem" not in animation
    assert animation["displays"] == "on no display yet"
    assert animation["frames"].startswith("8 of its 16 frames")
    every = await call(api, "geekmagic__render_view", view=view_id, frames=60)
    assert every["animation"]["frames"].startswith("16 of its 16 frames")


async def test_animation_report_flags_an_oversized_gif(hass: HomeAssistant) -> None:
    rendered = Rendered(b"png", {}, True, 2.0, 10, 20, gif=b"x" * (500 * 1024), sheet=b"png")
    MockConfigEntry(domain=DOMAIN, title="Desk", options={"assigned_views": ["v"]}).add_to_hass(
        hass
    )
    MockConfigEntry(
        domain=DOMAIN,
        title="Hall",
        options={"assigned_views": ["v"], "enable_animations": True},
    ).add_to_hass(hass)
    report = _animation_report(hass, rendered, "v")
    assert report["displays"] == {
        "Desk": "shows its first frame: its Animations switch is off",
        "Hall": "plays it",
    }
    assert report["gif_kb"] == 500
    assert report["problem"].startswith(
        "the GIF is 500 KB, over the display's 400 KB upload: it shows the first frame"
    )
    failed = _animation_report(hass, Rendered(b"png", {}, True, 2.0, 10, 20))
    assert failed["problem"] == "a frame failed to render: displays get the still"
