"""What the agent did: its tool calls, read from the stream-json transcript.

Also how a call is classified: a write to a view, a render that tries
unsaved changes, stand-in values.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

    from bootstrap import Json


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
