"""What every scenario asks: its new views, clean, looked at, on the display."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from mcp_client import Snapshot

from ..transcript import EDITS, VIEW_CHANGES

if TYPE_CHECKING:
    from bootstrap import HA, Json
    from mcp_client import MCP

    from ..scenarios import Scenario
    from ..transcript import Transcript
    from . import Checks, Views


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
