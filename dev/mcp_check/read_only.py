"""Read-only mode: only the read-only tools listed, writes refused, drafts still tried."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mcp_client import ALL_TOOLS, mcp_server_options, set_mcp_server_options

from .editing import SEEDED
from .listing import HINTS

if TYPE_CHECKING:
    from .context import Context


READ_ONLY = {name for name, (read_only, _, _) in HINTS.items() if read_only}


async def run(ctx: Context) -> None:
    ha, mcp, entry_id, options, check = ctx.ha, ctx.mcp, ctx.entry_id, ctx.options, ctx.check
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
