"""Each view rendered once more: no errors logged, the images kept for the gallery."""

from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING

from bootstrap import HA_URL
from mcp_client import log_entries_since, mentions_geekmagic

if TYPE_CHECKING:
    from pathlib import Path

    from bootstrap import HA
    from mcp_client import MCP

    from . import Checks, Views


async def check_final_render(ha: HA, mcp: MCP, views: Views, run: Path, check: Checks) -> None:
    """Render each view once more: no errors in the log; keep the images for the gallery."""
    since = time.time()
    for index, view in enumerate(views.values(), 1):
        report = await mcp.call("geekmagic__render_view", view=view["id"])
        await _save_image(ha, report.get("image_url"), run / f"final-{index}.png")
        frames = (report.get("animation") or {}).get("frames_url")
        await _save_image(ha, frames, run / f"final-{index}-frames.png")
    errors = [
        e.get("message")
        for e in await log_entries_since(ha, since)
        if e.get("level") == "ERROR" and mentions_geekmagic(e)
    ]
    check(not errors, "its final renders log no errors (template errors included)", errors)


async def _save_image(ha: HA, url: str | None, path: Path) -> None:
    if not url:
        return
    async with ha.session.get(f"{HA_URL}{url[url.index('/api/') :]}") as resp:
        if resp.status == 200:
            await asyncio.to_thread(path.write_bytes, await resp.read())
