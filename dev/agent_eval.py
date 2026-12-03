"""Judge an AI agent's GeekMagic task over MCP by what it leaves behind.

``scripts/dev-ha agent-eval [scenario ...]`` runs each scenario in three
steps; this script is the first and the last:

1. ``prepare``: drop the views an earlier kept run left under the
   scenario's view name, note the views and displays, and expose every AI
   tool on the MCP Server.
2. (dev-ha) A headless Claude Code agent gets the scenario's prompt
   (``agent_evals/<scenario>.md``) and only two MCP servers: the dev HA's
   and ``screen_mcp.py`` to look at renders. No built-in tools (no shell,
   no files), no user settings, hooks, CLAUDE.md or memory.
3. ``check``: deterministic checks on the state the agent left (its view,
   the widgets and entities, the display, that nothing else changed) and on
   its transcript (it looked at its last version), then everything is put
   back unless ``--keep``. ``report.md`` lands in the run's folder with the
   transcript and every frame the agent looked at (``seen/``), and a line
   in ``agent-runs/index.tsv`` to compare runs.

An agent's path differs from run to run; the checks judge only the outcome
a competent run must reach, so they hold for any good run.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import aiohttp
from bootstrap import HA, TOKEN_FILE, Json
from mcp_client import (
    ALL_TOOLS,
    MCP,
    Snapshot,
    log_entries_since,
    mcp_server_entry,
    mcp_server_options,
    mentions_geekmagic,
    set_mcp_server_options,
)

RUNS = Path("/state/agent-runs")
VIEW_NAMES = {"desk": "Desk", "html": "Desk HTML"}
EDITS = {
    "geekmagic__create_view",
    "geekmagic__set_widget",
    "geekmagic__edit_widget",
    "geekmagic__clear_widget",
    "geekmagic__update_view",
}
# What render_view takes to try unsaved changes: its image is not the saved view's
DRAFT_ARGS = {
    "layout",
    "theme",
    "set_widgets",
    "edit_widgets",
    "clear_slots",
    "states",
    "forecasts",
}


@dataclass
class Call:
    """One tool call from the transcript."""

    tool: str
    args: Json
    error: str | None = None
    result: str = ""

    @property
    def image_url(self) -> str | None:
        """The render link a GeekMagic tool returned, if any."""
        try:
            data = json.loads(self.result)
        except ValueError:
            return None
        return data.get("image_url") if isinstance(data, dict) else None


@dataclass
class Transcript:
    calls: list[Call] = field(default_factory=list)
    denied: list[str] = field(default_factory=list)
    result: Json = field(default_factory=dict)

    @classmethod
    def read(cls, path: Path) -> Transcript:
        transcript = cls()
        by_id: dict[str, Call] = {}
        if not path.exists():
            return transcript
        for line in path.read_text().splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("type") == "result":
                transcript.result = event
            if event.get("subtype") == "permission_denied":
                transcript.denied.append(str(event.get("tool_name")))
            content = (event.get("message") or {}).get("content")
            for block in content if isinstance(content, list) else []:
                if block.get("type") == "tool_use":
                    name = block["name"].removeprefix("mcp__ha__").removeprefix("mcp__screen__")
                    call = Call(name, block.get("input") or {})
                    by_id[block["id"]] = call
                    transcript.calls.append(call)
                elif block.get("type") == "tool_result" and (
                    call := by_id.get(block.get("tool_use_id", ""))
                ):
                    if block.get("is_error"):
                        call.error = _text(block.get("content"))
                    else:
                        call.result = _text(block.get("content"))
        return transcript


def _text(content: Any) -> str:
    if isinstance(content, list):
        return " ".join(part.get("text", f"<{part.get('type')}>") for part in content)
    return str(content)


class Checks:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.failed = 0
        self.passed = 0

    def __call__(self, ok: Any, what: str, detail: Any = None) -> bool:
        if ok:
            self.passed += 1
            self.lines.append(f"- ok: {what}")
        else:
            self.failed += 1
            self.lines.append(
                f"- **FAIL**: {what}" + (f" ({detail})" if detail is not None else "")
            )
        return bool(ok)


# ---------------------------------------------------------------- checks ---


async def check_view(
    ha: HA, mcp: MCP, *, scenario: str, before: Snapshot, transcript: Transcript, check: Checks
) -> Json | None:
    """What every scenario asks: one new view, clean, on the display, nothing else touched."""
    name = VIEW_NAMES[scenario]
    after = await Snapshot.take(ha)
    new = [v for v in after.views.values() if v["id"] not in before.views]
    mine = [v for v in new if v.get("name", "").lower() == name.lower()]
    check(len(mine) == 1, f'one new view named "{name}"', [v.get("name") for v in new])
    check(len(new) == len(mine), "no other views left behind", [v.get("name") for v in new])
    changed = [v.get("name") for i, v in before.views.items() if after.views.get(i, v) != v]
    gone = [v.get("name") for i, v in before.views.items() if i not in after.views]
    check(not changed and not gone, "existing views untouched", {"changed": changed, "gone": gone})
    if not mine:
        return None
    view = mine[0]

    report = await mcp.call("geekmagic__render_view", view=view["id"])
    problems = {s["slot"]: s["problems"] for s in report["slots"] if s.get("problems")}
    check(not problems, "render_view reports no problems", problems)

    for entry_id, display in before.displays.items():
        now = after.displays.get(entry_id, {})
        assigned = now.get("assigned_views", [])
        kept = [v for v in assigned if v in display["assigned_views"]]
        check(view["id"] in assigned, f"{display.get('name')}: the view is assigned", assigned)
        check(
            kept == display["assigned_views"],
            f"{display.get('name')}: its other views kept, in order",
            assigned,
        )
        on_screen = now.get("current_view_id") == view["id"]
        if not on_screen and now.get("cycle_interval"):  # rotated on since
            on_screen = any(
                c.tool == "geekmagic__show_view" and not c.error and _is(c.args.get("view"), view)
                for c in transcript.calls
            )
        check(on_screen, f"{display.get('name')}: showing it", now.get("current_view_id"))

    edits = [
        i
        for i, c in enumerate(transcript.calls)
        if c.tool in EDITS
        and not c.error
        and (_is(c.args.get("view"), view) or _is(c.args.get("name"), view))
    ]
    last = max(edits, default=-1)
    # The last version's renders: what the last write returned, and plain
    # render_view calls after it (a draft's image is not the saved view)
    renders = [transcript.calls[last]] if last >= 0 else []
    renders += [
        c
        for c in transcript.calls[last + 1 :]
        if c.tool == "geekmagic__render_view"
        and not c.error
        and _is(c.args.get("view"), view)
        and not _is_draft(c)
    ]
    urls = {url for c in renders if (url := c.image_url)}
    check(urls, "rendered its last version")
    check(
        any(c.tool == "view_image" and c.args.get("url") in urls for c in transcript.calls),
        "looked at its last version",
    )
    return view


def _is(ref: Any, view: Json) -> bool:
    return isinstance(ref, str) and ref.lower() in (view["id"], view.get("name", "").lower())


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


async def check_desk(ha: HA, view: Json, check: Checks) -> None:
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


async def check_html(ha: HA, view: Json, check: Checks) -> None:
    widgets = view.get("widgets", [])
    html = [w for w in widgets if w["type"] == "html"]
    check(html, "built from HTML widgets", [w["type"] for w in widgets])
    check(
        all(str(w.get("options", {}).get("html", "")).strip() for w in html),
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


SCENARIO_CHECKS = {"desk": check_desk, "html": check_html}


async def check_final_render(ha: HA, mcp: MCP, view: Json, check: Checks) -> None:
    """Render the view once more: no template or other errors in the log."""
    since = time.time()
    await mcp.call("geekmagic__render_view", view=view["id"])
    errors = [
        e.get("message")
        for e in await log_entries_since(ha, since)
        if e.get("level") == "ERROR" and mentions_geekmagic(e)
    ]
    check(not errors, "its final render logs no errors (template errors included)", errors)


# ----------------------------------------------------------------- report ---


def metrics(transcript: Transcript) -> list[str]:
    result = transcript.result
    calls = Counter(c.tool for c in transcript.calls)
    lines = [
        f"- turns: {result.get('num_turns')}, cost: ${result.get('total_cost_usd', 0):.2f}, "
        f"duration: {result.get('duration_ms', 0) / 1000:.0f}s, "
        f"ended in error: {result.get('is_error')}",
        f"- tool calls: {len(transcript.calls)} "
        f"({', '.join(f'{tool} x{n}' for tool, n in calls.most_common())})",
        f"- HTML writes: {sum(1 for c in transcript.calls if _writes_html(c))}, "
        f"drafts rendered: {sum(1 for c in transcript.calls if _is_draft(c))}, "
        f"frames looked at: {calls.get('view_image', 0)}",
        f"- GeekMagic tool output: {geekmagic_chars(transcript)} characters",
    ]
    if transcript.denied:
        lines.append(f"- denied: {', '.join(transcript.denied)}")
    lines.extend(
        f"- error from {call.tool}: {call.error[:400]}" for call in transcript.calls if call.error
    )
    return lines


def _is_draft(call: Call) -> bool:
    return call.tool == "geekmagic__render_view" and bool(DRAFT_ARGS & set(call.args))


def _writes_html(call: Call) -> bool:
    if call.tool == "geekmagic__edit_widget":
        return bool(call.args.get("html_edits") or "html" in (call.args.get("options") or {}))
    widgets = call.args.get("widgets") or [call.args]
    return call.tool in EDITS and any(
        isinstance(w, dict) and w.get("type") == "html" for w in widgets
    )


def geekmagic_chars(transcript: Transcript) -> int:
    """How much text the GeekMagic tools returned: what the agent had to read."""
    return sum(
        len(c.result or c.error or "") for c in transcript.calls if c.tool.startswith("geekmagic__")
    )


def _save_before(run: Path, snapshot: Snapshot, options: Json) -> None:
    run.mkdir(parents=True, exist_ok=True)
    (run / "before.json").write_text(json.dumps({**asdict(snapshot), "mcp_options": options}))


def _load_before(run: Path) -> tuple[Snapshot, Json]:
    saved = json.loads((run / "before.json").read_text())
    options = saved.pop("mcp_options")
    return Snapshot(**saved), options


def _save_report(run: Path, report: str, row: tuple[Any, ...]) -> None:
    (run / "report.md").write_text(report)
    with (RUNS / "index.tsv").open("a") as index:
        index.write("\t".join(str(x) for x in row) + "\n")


async def prepare(ha: HA, scenario: str, run: Path) -> None:
    name = VIEW_NAMES[scenario].lower()
    stale = [
        v for v in (await Snapshot.take(ha)).views.values() if v.get("name", "").lower() == name
    ]
    for view in stale:
        await ha.ws_call("geekmagic/views/delete", view_id=view["id"])
        print(f"deleted {view['name']!r} ({view['id']}) from an earlier run")
    entry_id = await mcp_server_entry(ha)
    options = await mcp_server_options(ha, entry_id)
    _save_before(run, await Snapshot.take(ha), options)
    await set_mcp_server_options(ha, entry_id, {**options, **ALL_TOOLS})


async def judge(ha: HA, scenario: str, run: Path, keep: bool) -> int:
    before, options = _load_before(run)
    transcript = Transcript.read(run / "transcript.jsonl")
    mcp = MCP(ha)
    checks = Checks()
    try:
        view = await check_view(
            ha, mcp, scenario=scenario, before=before, transcript=transcript, check=checks
        )
        if view is not None:
            await SCENARIO_CHECKS[scenario](ha, view, checks)
            await check_final_render(ha, mcp, view, checks)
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
    _save_report(run, report, row)
    return 1 if checks.failed else 0


async def main(argv: list[str]) -> int:
    step, scenario, run_name = argv[:3]
    if scenario not in VIEW_NAMES:
        print(f"unknown scenario {scenario!r}; scenarios: {', '.join(VIEW_NAMES)}")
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
