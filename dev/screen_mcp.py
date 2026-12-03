"""An MCP server that shows an agent its GeekMagic renders, for agent evals.

The agent ``scripts/dev-ha agent-eval`` runs has no shell and no files:
its only tools are Home Assistant's MCP Server and this one. ``view_image``
fetches an image link ``geekmagic__render_view`` returned, and nothing
else, enlarges the 240x240 frame so a model can make out its pixels, and
returns it as an MCP image. A copy of each frame goes into the folder
given as the first argument (the run's ``seen/``).

MCP over stdio: JSON-RPC, one message per line. Runs in the HA image
(Pillow), so the links go to Home Assistant on the compose network.
"""

from __future__ import annotations

import base64
import io
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image

HA_URL = os.environ.get("HA_URL", "http://homeassistant:8123")
RENDER_PATH = "/api/geekmagic/render/"
SCALE = 3

TOOL = {
    "name": "view_image",
    "title": "Look at a render",
    "description": (
        "Look at an image_url from geekmagic__render_view: the frame the display "
        f"would show, enlarged {SCALE}x (nearest neighbour, so pixels stay sharp)."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {"url": {"type": "string", "description": "image_url from render_view"}},
        "required": ["url"],
    },
    "annotations": {"readOnlyHint": True, "openWorldHint": False},
}


def view_image(url: str, seen: Path | None, number: int) -> list[dict[str, Any]]:
    """The render at ``url``, enlarged, as MCP content."""
    parts = urllib.parse.urlsplit(url)
    if not parts.path.startswith(RENDER_PATH):
        raise ValueError(f"Only render_view image links ({RENDER_PATH}...) can be viewed")
    with urllib.request.urlopen(f"{HA_URL}{parts.path}?{parts.query}", timeout=30) as resp:  # noqa: S310
        data = resp.read()
    frame = Image.open(io.BytesIO(data)).convert("RGB")
    if seen is not None:
        (seen / f"{number:02d}.png").write_bytes(data)
    big = frame.resize((frame.width * SCALE, frame.height * SCALE), Image.Resampling.NEAREST)
    out = io.BytesIO()
    big.save(out, "PNG")
    return [
        {
            "type": "image",
            "data": base64.b64encode(out.getvalue()).decode(),
            "mimeType": "image/png",
        },
        {"type": "text", "text": f"{frame.width}x{frame.height} frame, shown {SCALE}x"},
    ]


def answer(message: dict[str, Any], seen: Path | None, number: int) -> dict[str, Any]:
    """The JSON-RPC reply to one request."""
    method = message.get("method")
    if method == "initialize":
        version = message.get("params", {}).get("protocolVersion", "2025-06-18")
        result: Any = {
            "protocolVersion": version,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "screen", "version": "1"},
        }
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        try:
            result = {"content": view_image(message["params"]["arguments"]["url"], seen, number)}
        except Exception as err:
            result = {"content": [{"type": "text", "text": str(err)}], "isError": True}
    elif method == "ping":
        result = {}
    else:
        error = {"code": -32601, "message": f"Unknown method {method}"}
        return {"jsonrpc": "2.0", "id": message["id"], "error": error}
    return {"jsonrpc": "2.0", "id": message["id"], "result": result}


def main() -> None:
    seen = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if seen is not None:
        seen.mkdir(parents=True, exist_ok=True)
    calls = 0
    for line in sys.stdin:
        if not line.strip():
            continue
        message = json.loads(line)
        if "id" not in message:
            continue  # a notification
        if message.get("method") == "tools/call":
            calls += 1
        print(json.dumps(answer(message, seen, calls)), flush=True)


if __name__ == "__main__":
    main()
