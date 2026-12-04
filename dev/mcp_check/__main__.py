"""``scripts/dev-ha mcp-check``: the stages, in the order they run.

``python -m mcp_check``, in the devtools container (``/dev-tools`` on
``PYTHONPATH``).
"""

from __future__ import annotations

import asyncio
import re
import sys
import time

import aiohttp
from bootstrap import HA, HA_URL, TOKEN_FILE
from mcp_client import (
    ALL_TOOLS,
    MCP,
    Snapshot,
    mcp_server_entry,
    mcp_server_options,
    set_mcp_server_options,
)

from . import agents, editing, listing, log, read_only
from .checks import Checks
from .context import Context

# The stages in the order they run, by section. A stage that raises fails
# its section ("<section> ran to the end") and skips the rest of it; the
# next section still runs.
SECTIONS = (
    ("check_listing", (listing.run,)),
    ("check_read_only", (read_only.run,)),
    ("check_session", (editing.run, agents.run)),
    ("check_log", (log.run,)),
)


def _version(text: str) -> tuple[int, int]:
    year, month = (int(part) for part in re.findall(r"\d+", text)[:2])
    return year, month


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
        ctx = Context(ha, mcp, check, entry_id, options, started)
        try:
            await set_mcp_server_options(ha, entry_id, {**options, **ALL_TOOLS})
            for section, stages in SECTIONS:
                try:
                    for stage in stages:
                        await stage(ctx)
                except Exception as err:
                    check(False, f"{section} ran to the end", repr(err))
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
