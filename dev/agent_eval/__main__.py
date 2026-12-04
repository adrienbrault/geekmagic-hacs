"""The two steps ``scripts/dev-ha agent-eval`` runs: ``prepare`` and ``check``.

``python -m agent_eval prepare|check <scenario> <run> [--keep]``, in the
devtools container (``/dev-tools`` on ``PYTHONPATH``).
"""

from __future__ import annotations

import asyncio
import sys
from typing import TYPE_CHECKING

import aiohttp
from bootstrap import HA, TOKEN_FILE
from mcp_client import (
    ALL_TOOLS,
    MCP,
    Snapshot,
    mcp_server_entry,
    mcp_server_options,
    set_mcp_server_options,
)

from .checks import Checks
from .checks.renders import check_final_render
from .checks.views import check_views
from .gallery import GALLERY, write_gallery
from .report import geekmagic_chars, metrics
from .runs import RUNS, load_before, save_before, save_report
from .scenarios import SCENARIOS
from .transcript import Transcript

if TYPE_CHECKING:
    from pathlib import Path


async def prepare(ha: HA, scenario: str, run: Path) -> None:
    names = {name.lower() for name in SCENARIOS[scenario].views}
    stale = [
        v for v in (await Snapshot.take(ha)).views.values() if v.get("name", "").lower() in names
    ]
    for view in stale:
        await ha.ws_call("geekmagic/views/delete", view_id=view["id"])
        print(f"deleted {view['name']!r} ({view['id']}) from an earlier run")
    entry_id = await mcp_server_entry(ha)
    options = await mcp_server_options(ha, entry_id)
    save_before(run, await Snapshot.take(ha), options)
    await set_mcp_server_options(ha, entry_id, {**options, **ALL_TOOLS})


async def judge(ha: HA, scenario: str, run: Path, keep: bool) -> int:
    before, options = load_before(run)
    transcript = Transcript.read(run / "transcript.jsonl")
    mcp = MCP(ha)
    checks = Checks()
    spec = SCENARIOS[scenario]
    try:
        views = await check_views(
            ha, mcp, scenario=spec, before=before, transcript=transcript, check=checks
        )
        if len(views) == len(spec.views):
            await spec.checks(ha, mcp, views, transcript, checks)
        if views:
            await check_final_render(ha, mcp, views, run, checks)
    finally:
        undone = [] if keep else await before.restore(ha)
        await set_mcp_server_options(ha, await mcp_server_entry(ha), options)

    model = transcript.result.get("modelUsage") or {}
    report = "\n".join(
        [
            f"# Agent eval: {scenario} ({run.name})",
            "",
            f"Model: {', '.join(model) or 'unknown'}. "
            f"{checks.passed} passed, {checks.failed} failed.",
            "",
            "## Checks",
            *checks.lines,
            "",
            "## Run",
            *metrics(transcript),
            f"- afterwards: {'kept (KEEP=1)' if keep else ', '.join(undone) or 'nothing to undo'}",
            "",
            "## The agent's report",
            "",
            str(transcript.result.get("result", "(none)")),
            "",
        ]
    )
    print(report)
    result = transcript.result
    row = (
        run.name,
        scenario,
        ",".join(model),
        checks.passed,
        checks.failed,
        result.get("num_turns"),
        round(result.get("total_cost_usd") or 0, 2),
        round((result.get("duration_ms") or 0) / 1000),
        len(transcript.calls),
        geekmagic_chars(transcript),
    )
    save_report(run, report, row)
    write_gallery()
    print(f"All runs: dev/.state/agent-runs/{GALLERY}")
    return 1 if checks.failed else 0


async def main(argv: list[str]) -> int:
    step, scenario, run_name = argv[:3]
    if scenario not in SCENARIOS:
        print(f"unknown scenario {scenario!r}; scenarios: {', '.join(SCENARIOS)}")
        return 2
    run = RUNS / run_name
    async with aiohttp.ClientSession() as session:
        ha = HA(session, TOKEN_FILE.read_text().strip())
        try:
            if step == "prepare":
                await prepare(ha, scenario, run)
                return 0
            return await judge(ha, scenario, run, keep="--keep" in argv)
        finally:
            await ha.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
