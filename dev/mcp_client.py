"""Home Assistant's MCP Server as an MCP client sees it, for the dev tools.

Shared by ``mcp_check.py`` (deterministic checks) and ``agent_eval.py``
(an AI agent's run, judged by what it leaves behind). Both run in the HA
image, which ships aiohttp, against the dev HA (``scripts/dev-ha``).

MCP here is what a client sends: JSON-RPC over HTTP POST to ``/api/mcp``
(stateless streamable HTTP, one request per POST), with the dev user's
long-lived token. ``Snapshot`` puts the views and displays back as they
were, so a run can be repeated on the same dev HA.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from bootstrap import HA, HA_URL, Json

MCP_PATH = "/api/mcp"
# The MCP Server's options with every AI tool exposed (its own defaults)
ALL_TOOLS = {"all_llm_apis": True, "require_admin": True, "read_only": False}


class ToolError(Exception):
    """The server refused a call, or the tool returned an error."""


class MCP:
    """A minimal MCP client over the dev HA's session."""

    def __init__(self, ha: HA) -> None:
        self.ha = ha
        self._id = 0

    async def rpc(self, method: str, params: Json | None = None, path: str = MCP_PATH) -> Json:
        self._id += 1
        message = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or {}}
        headers = {**self.ha.headers, "Accept": "application/json, text/event-stream"}
        async with self.ha.session.post(f"{HA_URL}{path}", json=message, headers=headers) as resp:
            text = await resp.text()
            if resp.status >= 400:
                raise RuntimeError(f"{method} on {path} -> {resp.status}: {text[:300]}")
            if resp.content_type == "text/event-stream":
                text = next(line[5:] for line in text.splitlines() if line.startswith("data:"))
        reply = json.loads(text)
        if "error" in reply:
            raise ToolError(reply["error"].get("message", json.dumps(reply["error"])))
        return reply["result"]

    async def tools(self, path: str = MCP_PATH) -> dict[str, Json]:
        """The GeekMagic tools a client lists at ``path``, by name."""
        listed = (await self.rpc("tools/list", path=path))["tools"]
        return {tool["name"]: tool for tool in listed if tool["name"].startswith("geekmagic__")}

    async def call(self, tool: str, /, **arguments: Any) -> Any:
        """Call ``tool``; its JSON result, or ToolError with the text it returned."""
        result = await self.rpc("tools/call", {"name": tool, "arguments": arguments})
        text = "".join(part.get("text", "") for part in result.get("content", []))
        if result.get("isError"):
            raise ToolError(text)
        return json.loads(text)


# ------------------------------------------------------------ MCP Server ---


async def mcp_server_entry(ha: HA) -> str:
    """The MCP Server's config entry id, adding the integration if needed."""
    path = "/api/config/config_entries/entry?domain=mcp_server"
    if not (entries := await ha.rest("GET", path)):
        flow = await ha.rest("POST", "/api/config/config_entries/flow", {"handler": "mcp_server"})
        if flow["type"] == "form":
            flow = await ha.rest("POST", f"/api/config/config_entries/flow/{flow['flow_id']}", {})
        if flow["type"] != "create_entry":
            raise RuntimeError(f"could not add the MCP Server: {flow}")
        entries = await ha.rest("GET", path)
    return entries[0]["entry_id"]


async def _options_flow(ha: HA, entry_id: str) -> Json:
    return await ha.rest("POST", "/api/config/config_entries/options/flow", {"handler": entry_id})


async def mcp_server_options(ha: HA, entry_id: str) -> Json:
    """The MCP Server's options, as its options form shows them."""
    flow = await _options_flow(ha, entry_id)
    async with ha.session.delete(
        f"{HA_URL}/api/config/config_entries/options/flow/{flow['flow_id']}", headers=ha.headers
    ):
        pass
    return {field["name"]: field["default"] for field in flow["data_schema"] if "default" in field}


async def set_mcp_server_options(ha: HA, entry_id: str, options: Json) -> None:
    """Save ``options`` through the MCP Server's options form."""
    flow = await _options_flow(ha, entry_id)
    data = dict(options)
    if data.get("all_llm_apis"):
        data.pop("llm_hass_api", None)  # only asked for when not exposing all
    result = await ha.rest(
        "POST", f"/api/config/config_entries/options/flow/{flow['flow_id']}", data
    )
    if result["type"] != "create_entry":
        raise RuntimeError(f"MCP Server options not saved: {result}")


# -------------------------------------------------------------- snapshot ---


@dataclass
class Snapshot:
    """The views and displays at one moment, to compare with and go back to."""

    views: dict[str, Json]
    displays: dict[str, Json]

    @classmethod
    async def take(cls, ha: HA) -> Snapshot:
        views = (await ha.ws_call("geekmagic/views/list"))["views"]
        displays = (await ha.ws_call("geekmagic/devices/list"))["devices"]
        return cls({v["id"]: v for v in views}, {d["entry_id"]: d for d in displays})

    async def restore(self, ha: HA) -> list[str]:
        """Undo every change since: added views go, changed ones come back."""
        now = await Snapshot.take(ha)
        undone = []
        for view_id, view in now.views.items():
            if view_id not in self.views:
                await ha.ws_call("geekmagic/views/delete", view_id=view_id)
                undone.append(f"deleted view {view.get('name')!r}")
            elif view != (old := self.views[view_id]):
                fields = {k: old[k] for k in ("name", "layout", "theme", "widgets") if k in old}
                await ha.ws_call("geekmagic/views/update", view_id=view_id, **fields)
                undone.append(f"restored view {old.get('name')!r}")
        for entry_id, display in self.displays.items():
            current = now.displays.get(entry_id)
            if current is None:
                continue
            if current["assigned_views"] != display["assigned_views"]:
                await ha.ws_call(
                    "geekmagic/devices/assign_views",
                    entry_id=entry_id,
                    view_ids=display["assigned_views"],
                )
                undone.append(f"restored {display.get('name')}'s views")
            shown = display.get("current_view_id")
            if shown and current.get("current_view_id") != shown:
                await ha.ws_call("geekmagic/devices/show_view", entry_id=entry_id, view_id=shown)
                undone.append(f"showed {self.views.get(shown, {}).get('name')!r} again")
        return undone


async def log_entries_since(ha: HA, since: float) -> list[Json]:
    """System log entries (warnings and errors) first or last seen after ``since``."""
    entries = await ha.ws_call("system_log/list")
    return [e for e in entries if max(e.get("timestamp", 0), e.get("first_occurred", 0)) > since]


def mentions_geekmagic(entry: Json) -> bool:
    """A log entry from the integration, or about it."""
    text = " ".join(
        str(part) for part in (entry.get("name"), entry.get("message"), entry.get("source"))
    )
    return "geekmagic" in text.lower()
