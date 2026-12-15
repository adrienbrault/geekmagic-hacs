"""Listing (/api/mcp): every GeekMagic tool, titled, with its MCP hints and schema."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .context import Context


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
    "geekmagic__set_view_overrides": (False, True, True),
    "geekmagic__show_view": (False, False, True),
}


async def run(ctx: Context) -> None:
    mcp, check = ctx.mcp, ctx.check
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
