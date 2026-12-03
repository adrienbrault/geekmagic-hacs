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
3. ``check``: deterministic checks on the state the agent left (its views,
   the widgets and entities, the display, that nothing else changed) and on
   its transcript (it looked at each view's last version), then everything
   is put back unless ``--keep``. ``report.md`` lands in the run's folder
   with the transcript, every frame the agent looked at (``seen/``) and the
   final render of each view (``final-*.png``), a line goes to
   ``agent-runs/index.tsv`` to compare runs, and ``agent-runs/index.html``
   shows every run, newest first, to review in a browser.

Scenarios (``SCENARIOS``): ``desk`` (ready-made widgets), ``html`` (custom
HTML), ``html-tailwind`` (the same, styled with the Tailwind option, to
compare), ``home`` (three views of many entity kinds, tested against
unlocked locks and unavailable sensors), ``animated`` (an ambitious
animated scene that has to fit the display's upload).

An agent's path differs from run to run; the checks judge only the outcome
a competent run must reach, so they hold for any good run.
"""

from __future__ import annotations

import asyncio
import html
import json
import re
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import aiohttp
from bootstrap import HA, HA_URL, TOKEN_FILE, Json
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

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

RUNS = Path("/state/agent-runs")
EDITS = {
    "geekmagic__create_view",
    "geekmagic__set_widget",
    "geekmagic__edit_widget",
    "geekmagic__clear_widget",
    "geekmagic__update_view",
}
# What render_view takes to try unsaved changes: its image is not the saved view
VIEW_CHANGES = {"layout", "theme", "set_widgets", "edit_widgets", "clear_slots"}
# Stand-in values: the saved view, with test data
STAND_INS = {"states", "forecasts", "histories"}
DRAFT_ARGS = VIEW_CHANGES | STAND_INS


@dataclass
class Call:
    """One tool call from the transcript."""

    tool: str
    args: Json
    error: str | None = None
    result: str = ""

    @property
    def data(self) -> Json:
        try:
            data = json.loads(self.result)
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    @property
    def image_url(self) -> str | None:
        """The render link a GeekMagic tool returned, if any."""
        return self.data.get("image_url")

    @property
    def image_urls(self) -> set[str]:
        """Every image of a render: the still and, if it animates, its frames."""
        animation = self.data.get("animation") or {}
        return {url for url in (self.image_url, animation.get("frames_url")) if url}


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

Views = dict[str, Json]  # the scenario's views the agent made, by name


async def check_views(
    ha: HA,
    mcp: MCP,
    *,
    scenario: Scenario,
    before: Snapshot,
    transcript: Transcript,
    check: Checks,
) -> Views:
    """What every scenario asks: its new views, clean, on the display, nothing else touched."""
    after = await Snapshot.take(ha)
    new = [v for v in after.views.values() if v["id"] not in before.views]
    views: Views = {}
    for name in scenario.views:
        mine = [v for v in new if v.get("name", "").lower() == name.lower()]
        check(len(mine) == 1, f'one new view named "{name}"', [v.get("name") for v in new])
        if mine:
            views[name] = mine[0]
    check(len(new) == len(views), "no other views left behind", [v.get("name") for v in new])
    changed = [v.get("name") for i, v in before.views.items() if after.views.get(i, v) != v]
    gone = [v.get("name") for i, v in before.views.items() if i not in after.views]
    check(not changed and not gone, "existing views untouched", {"changed": changed, "gone": gone})

    for name, view in views.items():
        label = f'"{name}": ' if len(scenario.views) > 1 else ""
        report = await mcp.call("geekmagic__render_view", view=view["id"])
        problems = {s["slot"]: s["problems"] for s in report["slots"] if s.get("problems")}
        check(not problems, f"{label}render_view reports no problems", problems)
        urls = last_version_images(transcript, view)
        check(urls, f"{label}rendered its last version")
        check(
            any(c.tool == "view_image" and c.args.get("url") in urls for c in transcript.calls),
            f"{label}looked at its last version",
        )

    new_ids = [views[name]["id"] for name in scenario.views if name in views]
    show = views.get(scenario.show or scenario.views[0])
    for entry_id, display in before.displays.items():
        now = after.displays.get(entry_id, {})
        assigned = now.get("assigned_views", [])
        kept = [v for v in assigned if v in display["assigned_views"]]
        where = display.get("name")
        check(
            new_ids and set(new_ids) <= set(assigned), f"{where}: the views are assigned", assigned
        )
        check(
            kept == display["assigned_views"], f"{where}: its other views kept, in order", assigned
        )
        if scenario.appended:
            check(
                assigned == [*display["assigned_views"], *new_ids],
                f"{where}: added after them, in order",
                assigned,
            )
        on_screen = show is not None and now.get("current_view_id") == show["id"]
        if show is not None and not on_screen and now.get("cycle_interval"):  # rotated on since
            on_screen = any(
                c.tool in ("geekmagic__show_view", "geekmagic__assign_views")
                and not c.error
                and _is(c.args.get("view") or c.args.get("show"), show)
                for c in transcript.calls
            )
        showing = show and show.get("name")
        check(on_screen, f"{where}: showing {showing}", now.get("current_view_id"))
    return views


def last_version_images(transcript: Transcript, view: Json) -> set[str]:
    """The images of a view's last saved version the agent was given.

    What its last write returned, and later render_view calls that change
    nothing in the view (stand-in values are the same version, tested).
    """
    edits = [
        i
        for i, c in enumerate(transcript.calls)
        if c.tool in EDITS
        and not c.error
        and (_is(c.args.get("view"), view) or _is(c.args.get("name"), view))
    ]
    last = max(edits, default=-1)
    renders = [transcript.calls[last]] if last >= 0 else []
    renders += [
        c
        for c in transcript.calls[last + 1 :]
        if c.tool == "geekmagic__render_view"
        and not c.error
        and _is(c.args.get("view"), view)
        and not VIEW_CHANGES & set(c.args)
    ]
    return {url for c in renders for url in c.image_urls}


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


def _sources(view: Json) -> str:
    """Every entity a view's widgets show, and every HTML template's text."""
    widgets = view.get("widgets", [])
    plain = " ".join(str(w.get("entity_id", "")) for w in widgets)
    return f"{plain} {_html_sources(widgets)} {json.dumps([w.get('options') for w in widgets])}"


def _stand_ins(transcript: Transcript) -> str:
    """Every stand-in value the agent tried, as one text to search."""
    return json.dumps(
        [
            {k: c.args[k] for k in STAND_INS if k in c.args}
            for c in transcript.calls
            if c.tool in ("geekmagic__render_view", "geekmagic__eval_template")
        ]
    ).lower()


async def check_desk(ha: HA, mcp: MCP, views: Views, transcript: Transcript, check: Checks) -> None:
    (view,) = views.values()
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


async def check_html(ha: HA, mcp: MCP, views: Views, transcript: Transcript, check: Checks) -> None:
    (view,) = views.values()
    widgets = view.get("widgets", [])
    html_widgets = [w for w in widgets if w["type"] == "html"]
    check(html_widgets, "built from HTML widgets", [w["type"] for w in widgets])
    check(
        all(str(w.get("options", {}).get("html", "")).strip() for w in html_widgets),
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


async def check_tailwind(
    ha: HA, mcp: MCP, views: Views, transcript: Transcript, check: Checks
) -> None:
    await check_html(ha, mcp, views, transcript, check)
    (view,) = views.values()
    html_widgets = [w for w in view.get("widgets", []) if w["type"] == "html"]
    check(
        html_widgets and all(w.get("options", {}).get("tailwind") is True for w in html_widgets),
        "every HTML widget has the Tailwind option on",
    )


LOCKS = (
    "lock.front_door",
    "lock.kitchen_door",
    "lock.poorly_installed_door",
    "lock.openable_lock",
)
THERMOSTATS = ("climate.heatpump", "climate.hvac", "climate.ecobee")


async def check_home(ha: HA, mcp: MCP, views: Views, transcript: Transcript, check: Checks) -> None:
    if now := views.get("Home: Now"):
        found = _sources(now)
        types = {w["type"] for w in now.get("widgets", [])}
        check("clock" in types or "now" in found, "Now: the time")
        check("weather." in found, "Now: the weather")
        check("sensor.outside_temperature" in found, "Now: the outside temperature")
        check("sensor.dev_room_temperature" in found, "Now: the indoor temperature")
    if security := views.get("Home: Security"):
        found = _sources(security)
        missing = [lock for lock in LOCKS if lock not in found]
        check(not missing, "Security: every lock", missing)
        check("light." in found, "Security: the lights")
        check("camera." in found, "Security: a camera picture")
    if climate := views.get("Home: Climate"):
        found = _sources(climate)
        missing = [t for t in THERMOSTATS if t not in found]
        check(not missing, "Climate: every thermostat", missing)
        humidity = any(
            w["type"] == "chart" and w.get("entity_id") == "sensor.outside_humidity"
            for w in climate.get("widgets", [])
        ) or re.search(r"history\(\s*['\"]sensor\.outside_humidity", found)
        check(humidity, "Climate: the outside humidity over the day")
    tried = _stand_ins(transcript)
    check('"lock.' in tried, "tried a lock in another state (stand-in states)")
    check("unavailable" in tried, "tried an unavailable sensor (stand-in states)")


async def check_animated(
    ha: HA, mcp: MCP, views: Views, transcript: Transcript, check: Checks
) -> None:
    (view,) = views.values()
    widgets = view.get("widgets", [])
    html_widgets = [w for w in widgets if w["type"] == "html"]
    check(html_widgets, "built from HTML widgets", [w["type"] for w in widgets])
    animated = [w for w in html_widgets if w.get("options", {}).get("animate")]
    check(animated, "an HTML widget animates (options.animate)")
    sources = _html_sources(widgets)
    check("@keyframes" in sources, "with CSS @keyframes")
    check("weather." in sources, "it reads a weather entity")
    report = await mcp.call("geekmagic__render_view", view=view["id"])
    animation = report.get("animation") or {}
    check(
        animation.get("gif_kb") and not animation.get("problem"),
        "its GIF renders and fits the display's upload",
        animation,
    )
    frames = {
        url
        for c in transcript.calls
        if c.tool == "geekmagic__render_view" or c.tool in EDITS
        for url in [(c.data.get("animation") or {}).get("frames_url")]
        if url
    }
    check(
        any(c.tool == "view_image" and c.args.get("url") in frames for c in transcript.calls),
        "looked at its animation frames",
    )
    tried = _stand_ins(transcript)
    conditions = [c for c in ("rainy", "snowy", "lightning") if c not in tried]
    check(not conditions, "tried rain, snow and a thunderstorm (stand-ins)", conditions)
    said = str(transcript.result.get("result", ""))
    check(
        re.search(r"animations?\b", said, re.IGNORECASE)
        and re.search(r"switch", said, re.IGNORECASE),
        "told me the display's Animations switch is off",
    )


@dataclass(frozen=True)
class Scenario:
    """A task (``agent_evals/<name>.md``): the views it makes and what they must hold."""

    views: tuple[str, ...]
    checks: Callable[[HA, MCP, Views, Transcript, Checks], Awaitable[None]]
    show: str | None = None  # the view the display must show (default: the first)
    appended: bool = False  # the views must come after the display's own, in order


SCENARIOS = {
    "desk": Scenario(("Desk",), check_desk),
    "html": Scenario(("Desk HTML",), check_html),
    "html-tailwind": Scenario(("Desk Tailwind",), check_tailwind),
    "home": Scenario(("Home: Now", "Home: Security", "Home: Climate"), check_home, appended=True),
    "animated": Scenario(("Weather Live",), check_animated, appended=True),
}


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


GALLERY = "index.html"
_GALLERY_CSS = """
body { font: 14px system-ui; background: #111; color: #ddd; margin: 24px; }
section { border-top: 1px solid #333; padding: 12px 0; }
h2 { font-size: 16px; margin: 0 0 4px; } .ok { color: #5c5; } .failed { color: #e66; }
.meta { color: #999; margin: 0 0 8px; } h3 { font-size: 13px; color: #aaa; margin: 10px 0 4px; }
.frames { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-start; }
figure { margin: 0; } figcaption { color: #888; font-size: 12px; text-align: center; }
img { height: 240px; border-radius: 8px; } img.sheet { height: 244px; }
pre { white-space: pre-wrap; background: #1a1a1a; padding: 12px; border-radius: 6px;
      max-width: 1000px; }
"""


def _band(title: str, figures: str) -> str:
    return f"<h3>{title}</h3><div class='frames'>{figures}</div>" if figures else ""


def write_gallery() -> None:
    """``agent-runs/index.html``: every run, newest first, with what it left and saw.

    Opened from disk: images are the runs' own files, by relative path.
    """
    index = RUNS / "index.tsv"
    rows = [line.split("\t") for line in index.read_text().splitlines() if line.strip()]
    sections = []
    for row in reversed(rows):
        name, scenario, model, passed, failed, turns, cost, seconds = row[:8]
        calls, chars = [*row[8:10], "?", "?"][:2]
        run = RUNS / name

        def figures(paths: list[Path], run_name: str = name) -> str:
            return "".join(
                f"<figure><img class='{'sheet' if 'frames' in p.stem else 'still'}' "
                f"src='{run_name}/{p.relative_to(RUNS / run_name)}' loading='lazy'>"
                f"<figcaption>{html.escape(p.stem)}</figcaption></figure>"
                for p in paths
            )

        final = sorted(run.glob("final-*.png"))
        seen = sorted((run / "seen").glob("*.png")) if (run / "seen").is_dir() else []
        report = (run / "report.md").read_text() if (run / "report.md").exists() else ""
        status = "ok" if failed == "0" else "failed"
        sections.append(
            f"<section><h2>{html.escape(name)} <span class='{status}'>{passed} passed, "
            f"{failed} failed</span></h2><p class='meta'>{html.escape(scenario)} · "
            f"{html.escape(model)} · {turns} turns · {calls} tool calls · {chars} characters "
            f"of GeekMagic output · ${cost} · {seconds}s</p>"
            + _band("What it left", figures(final))
            + _band("What it looked at", figures(seen))
            + f"<details><summary>report</summary><pre>{html.escape(report)}</pre></details>"
            "</section>"
        )
    (RUNS / GALLERY).write_text(
        "<!doctype html><meta charset='utf-8'><title>GeekMagic agent evals</title>"
        f"<style>{_GALLERY_CSS}</style><h1>GeekMagic agent evals, newest first</h1>"
        + "".join(sections)
    )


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
    _save_before(run, await Snapshot.take(ha), options)
    await set_mcp_server_options(ha, entry_id, {**options, **ALL_TOOLS})


async def judge(ha: HA, scenario: str, run: Path, keep: bool) -> int:
    before, options = _load_before(run)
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
    _save_report(run, report, row)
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
