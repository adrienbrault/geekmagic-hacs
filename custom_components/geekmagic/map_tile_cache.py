"""Map tiles kept on disk, as their server's caching headers allow (HA-free).

OpenStreetMap's tile policy (https://operations.osmfoundation.org/policies/tiles/)
asks apps to "Honour server caching headers (Cache-Control, Expires, Etag)",
to cache each tile "for at least 7 days" when those can't be read, to
"Keep a sufficient local cache to ensure that repeat views do not
unneccessarily re-download tiles", and to "Use Conditional Requests using
If-None-Match and If-Modified-Since when requesting tiles that have
expired". The Rain Radar's basemap is stitched once per place and kept in
memory, but a Home Assistant restart (or an update) used to download every
tile again; this cache keeps them across restarts.

``radar_source`` decides when to ask; everything here is plain file I/O
(blocking: run it in the executor) and header arithmetic:

- ``freshness``: until when a response may be used without asking the
  server again, and until when it may stand in for a failed request
- ``read`` / ``write``: one tile and its validators, under
  ``<root>/<style>/<z>/<x>/<y>.png`` with a ``.json`` sidecar that also
  holds the URL it came from (a tile of another URL is a miss)
- ``evict``: the least recently used tiles go once the cache is over
  ``MAX_BYTES``

Nothing here raises on a damaged cache: an unreadable entry is a miss.
"""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

_LOGGER = logging.getLogger(__name__)

# The policy's floor when a response carries no usable caching header
DEFAULT_LIFETIME = 7 * 24 * 3600
# Never revalidate a tile more often than this, whatever the headers say
# (a basemap that expires on every refresh would be fetched every refresh)
MIN_LIFETIME = 3600
# Disk the cache may use: a place's basemap is at most 9 tiles, of 5-45 KB
# (Streets, Satellite) or up to 95 KB (Dark's PNGs), so this holds about
# ten places of the heaviest map, beyond the eight radar_source keeps
MAX_BYTES = 8 * 1024 * 1024

# (map style, zoom, column, row) of a tile
TileKey = tuple[str, int, int, int]

_DIRECTIVE = re.compile(r"\s*([a-z-]+)\s*(?:=\s*\"?(\d+)\"?)?\s*", re.IGNORECASE)


@dataclass(frozen=True)
class CachedTile:
    """A tile's bytes and what its server said about reusing them."""

    url: str
    data: bytes
    etag: str | None
    last_modified: str | None
    # Wall-clock seconds: fresh until, then usable in place of a failed
    # request until stale_until (stale-if-error)
    fresh_until: float
    stale_until: float

    def is_fresh(self, now: float) -> bool:
        """Usable without asking the server."""
        return now < self.fresh_until

    def usable_on_error(self, now: float) -> bool:
        """Usable when asking the server failed."""
        return now < self.stale_until

    def conditional_headers(self) -> dict[str, str]:
        """The validators to revalidate it with (304 when unchanged)."""
        headers = {}
        if self.etag:
            headers["If-None-Match"] = self.etag
        if self.last_modified:
            headers["If-Modified-Since"] = self.last_modified
        return headers


def _http_date(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return parsedate_to_datetime(value).timestamp()
    except (TypeError, ValueError, IndexError, OverflowError):
        return None


def freshness(headers: Mapping[str, str], now: float) -> tuple[float, float]:
    """``(fresh_until, stale_until)`` of a response received at ``now``.

    ``Cache-Control: max-age`` (less the response's ``Age``) wins over
    ``Expires`` (relative to ``Date``), as HTTP caching says; neither
    readable gives ``DEFAULT_LIFETIME``. ``no-cache``/``no-store``/
    ``must-revalidate`` mean revalidate when it is due. Freshness is never
    shorter than ``MIN_LIFETIME``. ``stale-if-error`` extends how long the
    tile may stand in for a failed request; without it, as long as its
    fresh lifetime again.
    """
    directives: dict[str, int | None] = {}
    for part in (headers.get("Cache-Control") or "").split(","):
        if match := _DIRECTIVE.fullmatch(part):
            name, value = match.group(1).lower(), match.group(2)
            directives[name] = int(value) if value is not None else None

    lifetime: float | None = None
    if (max_age := directives.get("max-age")) is not None:
        try:
            age = max(0.0, float(headers.get("Age") or 0))
        except ValueError:
            age = 0.0
        lifetime = max_age - age
    elif (expires := _http_date(headers.get("Expires"))) is not None:
        date = _http_date(headers.get("Date")) or now
        lifetime = expires - date
    elif "Expires" in headers:
        lifetime = 0.0  # an invalid Expires means already expired
    if any(name in directives for name in ("no-cache", "no-store")):
        lifetime = 0.0
    if lifetime is None:
        lifetime = DEFAULT_LIFETIME
    lifetime = max(MIN_LIFETIME, lifetime)
    if "must-revalidate" in directives or "no-store" in directives:
        stale = 0.0
    elif (stale_if_error := directives.get("stale-if-error")) is not None:
        stale = float(stale_if_error)
    else:
        stale = lifetime
    return now + lifetime, now + lifetime + stale


def _paths(root: Path, key: TileKey) -> tuple[Path, Path]:
    style, z, x, y = key
    folder = root / style / str(int(z)) / str(int(x))
    return folder / f"{int(y)}.png", folder / f"{int(y)}.json"


def read(root: Path, key: TileKey, url: str) -> CachedTile | None:
    """The cached tile of ``url``, or None (blocking).

    Marks it recently used, for ``evict``.
    """
    image, sidecar = _paths(root, key)
    try:
        meta = json.loads(sidecar.read_text(encoding="utf-8"))
        if not isinstance(meta, dict) or meta.get("url") != url:
            return None
        data = image.read_bytes()
        tile = CachedTile(
            url=url,
            data=data,
            etag=meta.get("etag") if isinstance(meta.get("etag"), str) else None,
            last_modified=(
                meta["last_modified"] if isinstance(meta.get("last_modified"), str) else None
            ),
            fresh_until=float(meta["fresh_until"]),
            stale_until=float(meta["stale_until"]),
        )
        os.utime(image)
    except (OSError, ValueError, TypeError, KeyError):
        return None
    return tile


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        Path(tmp).replace(path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def write(root: Path, key: TileKey, tile: CachedTile) -> None:
    """Store a tile and its validators (blocking). Failures are logged, not raised."""
    image, sidecar = _paths(root, key)
    meta = {
        "url": tile.url,
        "etag": tile.etag,
        "last_modified": tile.last_modified,
        "fresh_until": tile.fresh_until,
        "stale_until": tile.stale_until,
    }
    try:
        _atomic_write(image, tile.data)
        _atomic_write(sidecar, json.dumps(meta).encode())
    except OSError as err:
        _LOGGER.debug("Could not cache map tile %s: %s", tile.url, err)


def evict(root: Path, max_bytes: int = MAX_BYTES) -> None:
    """Drop the least recently used tiles until the cache fits ``max_bytes`` (blocking)."""
    entries = []
    total = 0
    for image in root.rglob("*.png"):
        sidecar = image.with_suffix(".json")
        try:
            stat = image.stat()
            size = stat.st_size + (sidecar.stat().st_size if sidecar.exists() else 0)
        except OSError:
            # Gone between the glob and here (a concurrent eviction, a
            # manual cleanup): skip this tile, not the whole pass.
            continue
        entries.append((stat.st_mtime, size, image, sidecar))
        total += size
    for _, size, image, sidecar in sorted(entries, key=lambda entry: entry[0]):
        if total <= max_bytes:
            break
        for path in (image, sidecar):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                continue
        total -= size
