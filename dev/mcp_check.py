"""Check the GeekMagic AI tools over Home Assistant's MCP Server.

``scripts/dev-ha mcp-check`` runs it against the dev HA, as an MCP client
(Claude, ChatGPT, ...) would use it; CI's end-to-end job runs it on the
current stable Home Assistant. Every check is deterministic: the listing
and its hints, the read-only mode, an editing session with good and bad
calls, the render link, and the log. The views and displays are put back
as they were, and the MCP Server's options too.

Needs Home Assistant 2026.11+ (the tools join core's "Home Assistant" API
there); on an older core it says so and passes.
"""

from __future__ import annotations

import asyncio
import re
import struct
import sys
import time
from typing import Any

import aiohttp
from bootstrap import HA, HA_URL, TOKEN_FILE, Json
from mcp_client import (
    ALL_TOOLS,
    MCP,
    Snapshot,
    ToolError,
    log_entries_since,
    mcp_server_entry,
    mcp_server_options,
    mentions_geekmagic,
    set_mcp_server_options,
)

# Every tool, with its MCP hints: (readOnly, destructive, idempotent)
HINTS = {
    "geekmagic__get_catalog": (True, False, True),
    "geekmagic__get_views": (True, False, True),
    "geekmagic__find_entities": (True, False, True),
    "geekmagic__render_view": (True, False, True),
    "geekmagic__eval_template": (True, False, True),
    "geekmagic__create_view": (False, False, False),
    "geekmagic__duplicate_view": (False, False, False),
    "geekmagic__update_view": (False, True, True),
    "geekmagic__set_widget": (False, True, True),
    "geekmagic__edit_widget": (False, True, False),
    "geekmagic__clear_widget": (False, True, True),
    "geekmagic__delete_view": (False, True, False),
    "geekmagic__assign_views": (False, True, True),
    "geekmagic__show_view": (False, False, True),
}
READ_ONLY = {name for name, (read_only, _, _) in HINTS.items() if read_only}
# The bootstrap's views ("01 Overview (watchOS)" ...), which must render cleanly
SEEDED = re.compile(r"^\d\d ")
# What the HTML widget logs for the template the session breaks on purpose
DELIBERATE_ERROR = "Invalid Jinja template in HTML widget"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class Checks:
    """Prints each check as it runs; fails the run if any failed."""

    def __init__(self) -> None:
        self.failed: list[str] = []
        self.passed = 0

    def section(self, title: str) -> None:
        print(f"\n{title}", flush=True)

    def __call__(self, ok: Any, what: str, detail: Any = None) -> bool:
        if ok:
            self.passed += 1
            print(f"  ok    {what}", flush=True)
        else:
            self.failed.append(what)
            suffix = f"\n        {detail}" if detail is not None else ""
            print(f"  FAIL  {what}{suffix}", flush=True)
        return bool(ok)

    async def raises(self, call: Any, what: str, *expected: str) -> str:
        """Check that ``call`` is refused, with every ``expected`` text in the error."""
        try:
            result = await call
        except ToolError as err:
            text = str(err)
            missing = [e for e in expected if e not in text]
            self(not missing, what, f"error lacks {missing}: {text[:300]}" if missing else None)
            return text
        self(False, what, f"not refused: {str(result)[:200]}")
        return ""


def _version(text: str) -> tuple[int, int]:
    year, month = (int(part) for part in re.findall(r"\d+", text)[:2])
    return year, month


def _png_size(data: bytes) -> tuple[int, int] | None:
    if not data.startswith(PNG_SIGNATURE) or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


async def check_listing(mcp: MCP, check: Checks) -> None:
    check.section("Listing (/api/mcp)")
    init = await mcp.rpc(
        "initialize",
        {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "geekmagic-mcp-check", "version": "1"},
        },
    )
    check(init.get("serverInfo", {}).get("name"), f"initialize: {init.get('serverInfo')}")
    tools = await mcp.tools()
    check(set(tools) == set(HINTS), f"the {len(HINTS)} GeekMagic tools", sorted(tools))
    for name, (read_only, destructive, idempotent) in HINTS.items():
        tool = tools.get(name)
        if tool is None:
            continue
        hints = tool.get("annotations") or {}
        got = (hints.get("readOnlyHint"), hints.get("destructiveHint"), hints.get("idempotentHint"))
        check(
            tool.get("title")
            and got == (read_only, destructive, idempotent)
            and hints.get("openWorldHint") is False,
            f"{name}: titled, hints read_only={read_only} destructive={destructive} "
            f"idempotent={idempotent}, not open-world",
            f"title={tool.get('title')!r} annotations={hints}",
        )
        check(
            tool.get("inputSchema", {}).get("type") == "object",
            f"{name}: has an input schema",
            tool.get("inputSchema"),
        )


async def check_read_only(ha: HA, mcp: MCP, entry_id: str, options: Json, check: Checks) -> None:
    check.section("Read-only mode")
    await set_mcp_server_options(ha, entry_id, {**options, **ALL_TOOLS, "read_only": True})
    try:
        shown = await mcp_server_options(ha, entry_id)
        check(shown.get("read_only") is True, "the option is saved", shown)
        tools = await mcp.tools()
        check(set(tools) == READ_ONLY, "only the read-only tools are listed", sorted(tools))
        before = len((await ha.ws_call("geekmagic/views/list"))["views"])
        await check.raises(
            mcp.call("geekmagic__create_view", name="mcp-check read-only"),
            "a write is refused",
        )
        after = len((await ha.ws_call("geekmagic/views/list"))["views"])
        check(before == after, "and changes nothing", f"{before} views, then {after}")
        views = (await ha.ws_call("geekmagic/views/list"))["views"]
        seeded = next(v for v in views if SEEDED.match(v["name"]))
        draft = await mcp.call(
            "geekmagic__render_view",
            view=seeded["id"],
            set_widgets=[{"slot": 0, "type": "clock"}],
            states={"sensor.outside_temperature": "-12.5"},
        )
        unchanged = next(
            v
            for v in (await ha.ws_call("geekmagic/views/list"))["views"]
            if v["id"] == seeded["id"]
        )
        check(
            str(draft.get("draft", "")).startswith("not saved:") and unchanged == seeded,
            "render_view tries a draft in read-only mode, and saves nothing",
            draft.get("draft"),
        )
        per_api = await mcp.tools("/api/mcp/homeassistant")
        check(
            set(per_api) == set(HINTS),
            "/api/mcp/homeassistant still lists every tool (it ignores read-only)",
            sorted(per_api),
        )
    finally:
        await set_mcp_server_options(ha, entry_id, {**options, **ALL_TOOLS})


async def check_session(ha: HA, mcp: MCP, check: Checks) -> None:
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

    await check_built_for_agents(ha, mcp, display, name, check)


async def check_built_for_agents(ha: HA, mcp: MCP, display: Json, name: str, check: Checks) -> None:
    """One call per iteration: whole views, patches, drafts, text output, the display list."""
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

    stress = await mcp.call(
        "geekmagic__render_view",
        view=view_id,
        states={"sensor.outside_temperature": "-12.5 (estimated)"},
    )
    check(
        any("past the side" in p for p in stress["slots"][1].get("problems", [])),
        "render_view: stand-in states, and text past the cell is reported",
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
    frames = await _fetch(ha, animation.get("frames_url"))
    gif = await _fetch(ha, animation.get("gif_url"))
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


async def _fetch(ha: HA, url: str | None) -> bytes:
    """A render link's bytes, fetched without a login (b"" when there is none)."""
    if not url:
        return b""
    async with ha.session.get(f"{HA_URL}{url[url.index('/api/') :]}") as resp:
        return await resp.read() if resp.status == 200 else b""


async def check_render_link(ha: HA, url: str | None, check: Checks) -> None:
    check(url, "render_view: returns an image link")
    if not url:
        return
    path = url[url.index("/api/") :]
    async with ha.session.get(f"{HA_URL}{path}") as resp:  # no Authorization header
        data = await resp.read()
        check(
            resp.status == 200 and resp.content_type == "image/png",
            "the link serves a PNG without a login",
            f"{resp.status} {resp.content_type}",
        )
    check(_png_size(data) == (240, 240), "of the screen's size, 240x240", _png_size(data))
    check(len(url) < 120, "the link is short enough to copy", len(url))
    guessed = re.sub(r"render/[^/.]+\.png", "render/guessed.png", path)
    async with ha.session.get(f"{HA_URL}{guessed}") as resp:
        check(resp.status == 404, "a made-up link serves nothing", resp.status)


async def check_log(ha: HA, since: float, check: Checks) -> None:
    check.section("Log")
    entries = await log_entries_since(ha, since)
    errors = [
        e
        for e in entries
        if e.get("level") == "ERROR"
        and mentions_geekmagic(e)
        and e.get("message") != [DELIBERATE_ERROR]
    ]
    check(not errors, "no GeekMagic errors", [e.get("message") for e in errors])
    tool_warnings = [
        e
        for e in entries
        if e.get("name", "").startswith(
            ("homeassistant.helpers.llm", "homeassistant.components.mcp")
        )
        and mentions_geekmagic(e)
    ]
    check(
        not tool_warnings,
        "no warnings about the tools (name prefix, integration tag)",
        [e.get("message") for e in tool_warnings],
    )


async def main() -> int:
    token = TOKEN_FILE.read_text().strip()
    async with aiohttp.ClientSession() as session:
        ha = HA(session, token)
        version = (await ha.rest("GET", "/api/config"))["version"]
        if _version(version) < (2026, 11):
            print(f"Home Assistant {version}: no AI tools before 2026.11, nothing to check")
            return 0
        print(f"Home Assistant {version}, MCP Server at {HA_URL}/api/mcp")
        check = Checks()
        mcp = MCP(ha)
        entry_id = await mcp_server_entry(ha)
        options = await mcp_server_options(ha, entry_id)
        snapshot = await Snapshot.take(ha)
        started = time.time()
        try:
            await set_mcp_server_options(ha, entry_id, {**options, **ALL_TOOLS})
            for section in (
                check_listing(mcp, check),
                check_read_only(ha, mcp, entry_id, options, check),
                check_session(ha, mcp, check),
                check_log(ha, started, check),
            ):
                try:
                    await section
                except Exception as err:
                    check(False, f"{section.__name__} ran to the end", repr(err))
        finally:
            undone = await snapshot.restore(ha)
            await set_mcp_server_options(ha, entry_id, options)
            await ha.close()
            print(f"\nPut back: {', '.join(undone) or 'nothing to undo'}")
        print(f"{check.passed} passed, {len(check.failed)} failed")
        for what in check.failed:
            print(f"  FAIL  {what}")
        return 1 if check.failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
