"""The run's numbers in ``report.md``: turns, cost, tool calls, errors."""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

from .transcript import DRAFT_ARGS, EDITS

if TYPE_CHECKING:
    from .transcript import Call, Transcript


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
