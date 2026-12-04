"""A render's image link: served without a login, the screen's size, short, unguessable."""

from __future__ import annotations

import re
import struct
from typing import TYPE_CHECKING

from bootstrap import HA_URL

if TYPE_CHECKING:
    from bootstrap import HA

    from .checks import Checks


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _png_size(data: bytes) -> tuple[int, int] | None:
    if not data.startswith(PNG_SIGNATURE) or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


async def fetch(ha: HA, url: str | None) -> bytes:
    """A render link's bytes, fetched without a login (b"" when there is none)."""
    if not url:
        return b""
    async with ha.session.get(f"{HA_URL}{url[url.index('/api/') :]}") as resp:
        return await resp.read() if resp.status == 200 else b""


async def check_render_link(ha: HA, url: str | None, check: Checks) -> None:
    check(url, "render_view: returns an image link")
    if not url:
        return
    path = url[url.index("/api/") :]
    async with ha.session.get(f"{HA_URL}{path}") as resp:  # no Authorization header
        data = await resp.read()
        check(
            resp.status == 200 and resp.content_type == "image/png",
            "the link serves a PNG without a login",
            f"{resp.status} {resp.content_type}",
        )
    check(_png_size(data) == (240, 240), "of the screen's size, 240x240", _png_size(data))
    check(len(url) < 120, "the link is short enough to copy", len(url))
    guessed = re.sub(r"render/[^/.]+\.png", "render/guessed.png", path)
    async with ha.session.get(f"{HA_URL}{guessed}") as resp:
        check(resp.status == 404, "a made-up link serves nothing", resp.status)
