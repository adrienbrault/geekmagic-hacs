"""Log: no GeekMagic errors, and no warnings about the tools."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mcp_client import log_entries_since, mentions_geekmagic

if TYPE_CHECKING:
    from .context import Context


# What the HTML widget logs for the template the session breaks on purpose
DELIBERATE_ERROR = "Invalid Jinja template in HTML widget"


async def run(ctx: Context) -> None:
    ha, since, check = ctx.ha, ctx.started, ctx.check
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
