"""An editing session: catalog, views, entities, writes good and bad, copies, the display."""

from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING

from .render_links import check_render_link

if TYPE_CHECKING:
    from .context import Context


# The bootstrap's views ("01 Overview (watchOS)" ...), which must render cleanly
SEEDED = re.compile(r"^\d\d ")


async def run(ctx: Context) -> None:
    ha, mcp, check = ctx.ha, ctx.mcp, ctx.check
    check.section("An editing session")
    catalog = await mcp.call("geekmagic__get_catalog")
    widget_types = catalog.get("widget_types", {})
    check(
        {"clock", "gauge", "weather", "chart", "html"} <= set(widget_types),
        "catalog: widget types",
        sorted(widget_types),
    )
    layouts = catalog.get("layouts", {})
    check(
        len(layouts.get("grid_2x2", {}).get("slots", [])) == 4,
        "catalog: grid_2x2 has 4 slots",
        layouts.get("grid_2x2"),
    )
    corners = [layouts.get(f"hero_corner_{c}", {}).get("slots") for c in ("bl", "br")]
    check(corners[0] != corners[1], "catalog: slots have positions (hero_corner_bl, _br differ)")
    template = widget_types.get("html", {}).get("template", {})
    check(
        {"functions", "helpers", "css", "rules"} <= set(template),
        "catalog: the html widget's template reference",
        sorted(template),
    )

    listing = await mcp.call("geekmagic__get_views")
    displays = listing.get("displays", [])
    check(displays, "get_views: lists the displays", listing.get("displays"))
    check(
        all("options" not in w for v in listing.get("views", []) for w in v.get("widgets", [])),
        "get_views: compact, no widget options",
    )
    for view in listing.get("views", []):
        if SEEDED.match(view["name"]):
            report = await mcp.call("geekmagic__render_view", view=view["view_id"])
            problems = {s["slot"]: s["problems"] for s in report["slots"] if s.get("problems")}
            check(not problems, f"seeded view {view['name']!r} renders without problems", problems)

    found = await mcp.call(
        "geekmagic__find_entities", query="outside temperature", widget_type="gauge"
    )
    ids = [e["entity_id"] for e in found.get("entities", [])]
    check(
        "sensor.outside_temperature" in ids, "find_entities: a gauge for outside temperature", ids
    )
    check(
        "binary_sensor.outside_temperature_battery_charging" not in ids,
        "find_entities: and nothing a gauge can't show (an on/off sensor)",
        ids,
    )
    weather = await mcp.call("geekmagic__find_entities", widget_type="weather")
    ids = [e["entity_id"] for e in weather.get("entities", [])]
    check(ids and all(i.startswith("weather.") for i in ids), "find_entities: weather only", ids)

    name = f"mcp-check {int(time.time())}"
    view = await mcp.call("geekmagic__create_view", name=name, layout="grid_2x2")
    view_id = view["view_id"]
    check(
        [s.get("problems") for s in view["slots"]] == [["empty"]] * 4,
        "create_view: four empty slots",
        view["slots"],
    )
    await mcp.call(
        "geekmagic__set_widget", view=view_id, slot=0, type="clock", options={"show_date": True}
    )
    await mcp.call(
        "geekmagic__set_widget",
        view=view_id,
        slot=1,
        type="gauge",
        entity_id="sensor.outside_temperature",
        options={"style": "ring"},
    )
    await mcp.call(
        "geekmagic__set_widget",
        view=view_id,
        slot=3,
        type="html",
        options={"html": "<div class='cell'>{{ states('sensor.outside_temperature') }}</div>"},
    )
    await check.raises(
        mcp.call(
            "geekmagic__set_widget",
            view=view_id,
            slot=2,
            type="gauge",
            entity_id="sensor.nope",
            options={"style": "donut"},
        ),
        "set_widget: a bad widget is refused with every problem",
        "sensor.nope",
        "style",
    )
    await check.raises(
        mcp.call("geekmagic__set_widget", view=view_id, slot=9, type="clock"),
        "set_widget: a slot the layout lacks is refused",
        "slot",
    )

    report = await mcp.call("geekmagic__render_view", view=name)  # by name
    problems = [s.get("problems") for s in report["slots"]]
    check(
        problems == [None, None, ["empty"], None],
        "render_view (by name): the refused widget was not saved",
        problems,
    )
    await check_render_link(ha, report.get("image_url"), check)

    # An html widget's mistakes: refused when it can't parse, else reported
    await check.raises(
        mcp.call(
            "geekmagic__set_widget", view=view_id, slot=2, type="html", options={"html": "{{ oops"}
        ),
        "set_widget: a template that doesn't parse is refused",
        "syntax error",
    )
    await mcp.call(
        "geekmagic__set_widget",
        view=view_id,
        slot=2,
        type="html",
        options={"html": "{{ is_number(states('sensor.outside_temperature')) }}"},
    )
    broken = await mcp.call("geekmagic__render_view", view=view_id)
    reported = " | ".join(broken["slots"][2].get("problems", []))
    check(
        "is_number" in reported and "UndefinedError" in reported,
        "render_view: an html widget's unknown name, and the error it caused",
        reported,
    )
    await mcp.call("geekmagic__clear_widget", view=view_id, slot=2)

    copy = await mcp.call("geekmagic__duplicate_view", view=view_id, name=f"{name} copy")
    check(copy["view_id"] != view_id, "duplicate_view: a new view")
    await mcp.call("geekmagic__clear_widget", view=copy["view_id"], slot=1)
    await mcp.call("geekmagic__update_view", view=copy["view_id"], layout="split_vertical")
    copied = await mcp.call("geekmagic__render_view", view=copy["view_id"])
    check(
        copied["layout"] == "split_vertical"
        and [s.get("problems") for s in copied["slots"]] == [None, ["empty"]],
        "clear_widget + update_view: the copy changed, slots re-fitted",
        copied["slots"],
    )
    original = await mcp.call("geekmagic__render_view", view=view_id)
    check(original["layout"] == "grid_2x2", "and the original did not")

    await mcp.call("geekmagic__create_view", name=name)  # a second view with that name
    text = await check.raises(
        mcp.call("geekmagic__render_view", view=name),
        "an ambiguous name is refused, naming the views it could be",
        view_id,
    )
    others = [v["view_id"] for v in listing.get("views", []) if v["name"] != name]
    check(
        not any(other in text for other in others),
        "and only those views",
        text[:300],
    )

    display = displays[0]
    assigned = [*display.get("assigned_views", []), view_id]
    result = await mcp.call(
        "geekmagic__assign_views", display=display["display_id"], views=assigned
    )
    ids = [v["view_id"] for v in result.get("assigned_views", [])]
    check(ids == assigned, "assign_views: the whole list, order kept", result)
    await mcp.call("geekmagic__show_view", display=display["name"], view=view_id)
    after = await mcp.call("geekmagic__get_views")
    shown = next((d for d in after["displays"] if d["display_id"] == display["display_id"]), {})
    check(shown.get("current_view_id") == view_id, "show_view (display by name): on screen", shown)

    ctx.display, ctx.name = display, name  # for agents.run, next
