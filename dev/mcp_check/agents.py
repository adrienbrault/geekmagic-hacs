"""Built for agents: whole views, template patches, drafts, eval_template, animation.

Then the view it built is assigned, shown, refused deletion while a
display has it, and deleted.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .render_links import fetch

if TYPE_CHECKING:
    from .context import Context


async def run(ctx: Context) -> None:
    """One call per iteration: whole views, patches, drafts, text output, the display list."""
    ha, mcp, display, name, check = ctx.ha, ctx.mcp, ctx.display, ctx.name, ctx.check
    check.section("Built for agents")
    hero = (
        "<div class='cell'><div style='font-size: 56px; white-space: nowrap'>"
        "{{ states('sensor.outside_temperature') }}°</div></div>"
    )
    built = await mcp.call(
        "geekmagic__create_view",
        name=f"{name} whole",
        layout="split_vertical",
        widgets=[
            {"slot": 0, "type": "clock"},
            {"slot": 1, "type": "html", "options": {"html": hero}},
        ],
    )
    view_id = built["view_id"]
    check(
        built.get("image_url") and [s.get("type") for s in built["slots"]] == ["clock", "html"],
        "create_view with widgets: one call, rendered",
        built,
    )
    check(hero not in str(built), "and the report doesn't echo the template")

    edited = await mcp.call(
        "geekmagic__edit_widget",
        view=view_id,
        slot=1,
        html_edits=[{"old": "font-size: 56px", "new": "font-size: 40px"}],
    )
    full = await mcp.call("geekmagic__get_views", view=view_id)
    html = full["view"]["widgets"][1]["options"]["html"]
    check(
        "font-size: 40px" in html and edited.get("image_url"),
        "edit_widget: html_edits change the template in place, and it renders",
        html,
    )
    await check.raises(
        mcp.call(
            "geekmagic__edit_widget", view=view_id, slot=1, html_edits=[{"old": "div", "new": "p"}]
        ),
        "edit_widget: an edit that matches more than once is refused",
        "exactly once",
    )

    # HTML text shrinks to fit down to 10px: only a reading too long even
    # there is cut with "…", and reported
    stress = await mcp.call(
        "geekmagic__render_view",
        view=view_id,
        states={
            "sensor.outside_temperature": (
                "-12.5 °C, estimated from the weather station two valleys away"
            )
        },
    )
    check(
        any('cut with "…"' in p for p in stress["slots"][1].get("problems", [])),
        "render_view: stand-in states, and text cut even at 10px is reported",
        stress["slots"][1],
    )
    output = await mcp.call(
        "geekmagic__eval_template",
        template="{{ states('sensor.outside_temperature') }}|"
        "{{ forecast('weather.demo_weather_south') | length }}",
    )
    check(
        "|" in output.get("output", "") and not output.get("problems"),
        "eval_template: the template's output as text",
        output,
    )
    in_cell = await mcp.call(
        "geekmagic__eval_template",
        view=view_id,
        slot=1,
        histories={"sensor.dev_room_temperature": {"values": [18, 21, 19], "hours": 7}},
        template="{% set h = history('sensor.dev_room_temperature') %}"
        "{{ h | length }}/{{ h.hours }}",
    )
    check(
        in_cell.get("output") == "3/7.0" and in_cell.get("cell") != "240x240",
        "eval_template: in a view's cell, with a stand-in history",
        in_cell,
    )

    spinner = (
        "<style>@keyframes spin { to { transform: rotate(360deg); } }"
        ".s { width: 80px; height: 16px; background: var(--primary); "
        "animation: spin 1.6s linear infinite; }</style>"
        "<div class='cell'><div class='s'></div></div>"
    )
    animated = await mcp.call(
        "geekmagic__render_view",
        view=view_id,
        set_widgets=[{"slot": 1, "type": "html", "options": {"html": spinner, "animate": True}}],
    )
    animation = animated.get("animation", {})
    frames = await fetch(ha, animation.get("frames_url"))
    gif = await fetch(ha, animation.get("gif_url"))
    check(
        frames.startswith(b"\x89PNG") and gif.startswith(b"GIF8") and not animation.get("problem"),
        "render_view: an animated draft returns its frames and GIF, within the upload",
        animation,
    )

    before = await mcp.call("geekmagic__get_views")
    current = next(d for d in before["displays"] if d["display_id"] == display["display_id"])
    added = await mcp.call(
        "geekmagic__assign_views", display=display["display_id"], add=[view_id], show=view_id
    )
    check(
        [v["view_id"] for v in added["assigned_views"]] == [*current["assigned_views"], view_id]
        and added.get("current_view_id") == view_id,
        "assign_views: add appends, show switches to it",
        added,
    )
    await check.raises(
        mcp.call("geekmagic__delete_view", view=view_id),
        "delete_view: a view a display has is refused",
        "take it off",
    )
    await mcp.call("geekmagic__assign_views", display=display["display_id"], remove=[view_id])
    deleted = await mcp.call("geekmagic__delete_view", view=view_id)
    check(deleted.get("deleted") == view_id, "delete_view: once off the display, deleted")
