"""Each scenario's own checks, on the views it made and what the agent tried."""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING

from ..transcript import EDITS, STAND_INS

if TYPE_CHECKING:
    from bootstrap import HA, Json
    from mcp_client import MCP

    from ..transcript import Transcript
    from . import Checks, Views


async def _state(ha: HA, entity_id: str | None) -> Json:
    if not entity_id:
        return {}
    try:
        return await ha.rest("GET", f"/api/states/{entity_id}")
    except RuntimeError:
        return {}


def _numeric(state: Json) -> bool:
    try:
        float(str(state.get("state")))
    except ValueError:
        return False
    return True


def _html_sources(widgets: list[Json]) -> str:
    """Everything the view's HTML widgets read: entities and templates."""
    return " ".join(
        f"{w.get('entity_id', '')} {w.get('options', {}).get('entity_id', '')} "
        f"{w.get('options', {}).get('html', '')}"
        for w in widgets
        if w["type"] == "html"
    )


def _sources(view: Json) -> str:
    """Every entity a view's widgets show, and every HTML template's text."""
    widgets = view.get("widgets", [])
    plain = " ".join(str(w.get("entity_id", "")) for w in widgets)
    return f"{plain} {_html_sources(widgets)} {json.dumps([w.get('options') for w in widgets])}"


def _stand_ins(transcript: Transcript) -> str:
    """Every stand-in value the agent tried, as one text to search."""
    return json.dumps(
        [
            {k: c.args[k] for k in STAND_INS if k in c.args}
            for c in transcript.calls
            if c.tool in ("geekmagic__render_view", "geekmagic__eval_template")
        ]
    ).lower()


async def check_desk(ha: HA, mcp: MCP, views: Views, transcript: Transcript, check: Checks) -> None:
    (view,) = views.values()
    widgets = {w["type"]: w for w in view.get("widgets", [])}
    check(
        {"clock", "gauge", "chart"} <= set(widgets), "a clock, a gauge and a chart", sorted(widgets)
    )
    # The Weather widget, or an HTML cell of the agent's own that reads a weather entity
    check(
        "weather" in widgets or "weather." in _html_sources(view.get("widgets", [])),
        "today's weather is shown",
        sorted(widgets),
    )
    if clock := widgets.get("clock"):
        check(clock.get("options", {}).get("show_date", True), "the clock shows the date")
    if gauge := widgets.get("gauge"):
        check(
            gauge.get("entity_id") == "sensor.outside_temperature",
            "the gauge shows the outside temperature",
            gauge.get("entity_id"),
        )
    if weather := widgets.get("weather"):
        check(
            str(weather.get("entity_id")).startswith("weather."),
            "the weather cell shows weather",
            weather.get("entity_id"),
        )
    if chart := widgets.get("chart"):
        state = await _state(ha, chart.get("entity_id"))
        unit = state.get("attributes", {}).get("unit_of_measurement")
        check(
            _numeric(state) and unit in ("°C", "%"),
            "the chart plots a temperature or humidity",
            f"{chart.get('entity_id')} ({unit})",
        )


async def check_html(ha: HA, mcp: MCP, views: Views, transcript: Transcript, check: Checks) -> None:
    (view,) = views.values()
    widgets = view.get("widgets", [])
    html_widgets = [w for w in widgets if w["type"] == "html"]
    check(html_widgets, "built from HTML widgets", [w["type"] for w in widgets])
    check(
        all(str(w.get("options", {}).get("html", "")).strip() for w in html_widgets),
        "every HTML widget has a template",
    )
    sources = _html_sources(widgets)
    check(
        "sensor.outside_temperature" in sources, "an HTML widget shows sensor.outside_temperature"
    )
    trend = "history(" in sources or any(w["type"] == "chart" for w in widgets)
    check(trend, "the indoor trend is drawn (history() in a template, or a chart)")
    check(
        any(w["type"] == "weather" for w in widgets) or "weather." in sources,
        "today's weather is shown",
    )


LOCKS = (
    "lock.front_door",
    "lock.kitchen_door",
    "lock.poorly_installed_door",
    "lock.openable_lock",
)
THERMOSTATS = ("climate.heatpump", "climate.hvac", "climate.ecobee")


async def check_home(ha: HA, mcp: MCP, views: Views, transcript: Transcript, check: Checks) -> None:
    if now := views.get("Home: Now"):
        found = _sources(now)
        types = {w["type"] for w in now.get("widgets", [])}
        check("clock" in types or "now" in found, "Now: the time")
        check("weather." in found, "Now: the weather")
        check("sensor.outside_temperature" in found, "Now: the outside temperature")
        check("sensor.dev_room_temperature" in found, "Now: the indoor temperature")
    if security := views.get("Home: Security"):
        found = _sources(security)
        missing = [lock for lock in LOCKS if lock not in found]
        check(not missing, "Security: every lock", missing)
        check("light." in found, "Security: the lights")
        check("camera." in found, "Security: a camera picture")
    if climate := views.get("Home: Climate"):
        found = _sources(climate)
        missing = [t for t in THERMOSTATS if t not in found]
        check(not missing, "Climate: every thermostat", missing)
        humidity = any(
            w["type"] == "chart" and w.get("entity_id") == "sensor.outside_humidity"
            for w in climate.get("widgets", [])
        ) or re.search(r"history\(\s*['\"]sensor\.outside_humidity", found)
        check(humidity, "Climate: the outside humidity over the day")
    tried = _stand_ins(transcript)
    check('"lock.' in tried, "tried a lock in another state (stand-in states)")
    check("unavailable" in tried, "tried an unavailable sensor (stand-in states)")


async def check_animated(
    ha: HA, mcp: MCP, views: Views, transcript: Transcript, check: Checks
) -> None:
    (view,) = views.values()
    widgets = view.get("widgets", [])
    html_widgets = [w for w in widgets if w["type"] == "html"]
    check(html_widgets, "built from HTML widgets", [w["type"] for w in widgets])
    animated = [w for w in html_widgets if w.get("options", {}).get("animate")]
    check(animated, "an HTML widget animates (options.animate)")
    sources = _html_sources(widgets)
    check("@keyframes" in sources, "with CSS @keyframes")
    check("weather." in sources, "it reads a weather entity")
    report = await mcp.call("geekmagic__render_view", view=view["id"])
    animation = report.get("animation") or {}
    check(
        animation.get("gif_kb") and not animation.get("problem"),
        "its GIF renders and fits the display's upload",
        animation,
    )
    frames = {
        url
        for c in transcript.calls
        if c.tool == "geekmagic__render_view" or c.tool in EDITS
        for url in [(c.data.get("animation") or {}).get("frames_url")]
        if url
    }
    check(
        any(c.tool == "view_image" and c.args.get("url") in frames for c in transcript.calls),
        "looked at its animation frames",
    )
    tried = _stand_ins(transcript)
    conditions = [c for c in ("rainy", "snowy", "lightning") if c not in tried]
    check(not conditions, "tried rain, snow and a thunderstorm (stand-ins)", conditions)
    said = str(transcript.result.get("result", ""))
    check(
        re.search(r"animations?\b", said, re.IGNORECASE)
        and re.search(r"switch", said, re.IGNORECASE),
        "told me the display's Animations switch is off",
    )
