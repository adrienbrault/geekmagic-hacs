"""Fetch and cache what the Rain Radar widget shows: radar frames and a basemap.

One cache per Home Assistant instance (``get_radar_cache``), shared by
every device coordinator and the panel preview, so N displays (and every
preview) showing one location fetch it once.

- Radar comes from LibreWXR (open EUMETNET OPERA data in Europe,
  national networks elsewhere) or RainViewer; both publish the same
  index (``weather-maps.json``) of the last two hours of frames, 10
  minutes apart, under rotating paths. Each source has its own index. It is refetched once
  its newest frame is ``INDEX_STALE_AFTER`` old (a new frame is due),
  never more often than ``INDEX_MIN_INTERVAL``, and ``INDEX_RETRY`` after
  a failure. A tile answering 410 (its path rotated out) refetches the
  index once.
- Radar tiles never change once published: each is fetched once, kept as
  raw bytes, and dropped when its path leaves the index. They are
  requested at the location rounded to 0.1° (the exact home location
  never leaves Home Assistant); the crop is shifted so home stays centred.
- The basemap (a ``MAP_STYLES`` entry: Esri's dark gray canvas or world
  imagery, or OpenStreetMap; a base under the radar and, for some,
  place names over it) is stitched once per location, zoom and style, in
  the executor, and kept in memory; a failure is retried after
  ``BASEMAP_RETRY``. Map servers only ever see tile indices.
- OpenStreetMap tiles (``MapStyle.persist``) are also kept on disk, under
  ``.storage/geekmagic.map_tiles`` (``map_tile_cache``), for as long as
  their caching headers allow, and revalidated with conditional requests
  once expired: a restart does not download them again, and the basemap
  is rebuilt when its tiles expire, as OpenStreetMap's tile policy asks.
- Every request carries the integration's own User-Agent
  (``USER_AGENT``): OpenStreetMap blocks generic library ones, Home
  Assistant's included, and every operator can tell this app's traffic
  apart and reach the project.

Only map tiles are written to disk. Nothing here raises: a failure keeps serving
what was fetched before (or nothing), and is logged at WARNING once, then
at DEBUG until a fetch succeeds again (always DEBUG for the preview).
Each location refreshes in a background task, and callers wait for it at
most their deadline: a slow server never holds a frame back longer.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING

from aiohttp import ClientTimeout
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import STORAGE_DIR
from homeassistant.loader import async_get_integration
from homeassistant.util.hass_dict import HassKey
from multidict import CIMultiDict
from PIL import Image, ImageEnhance

from . import map_tile_cache
from .const import DOMAIN
from .radar_tiles import (
    REGION_PX,
    SCHEME_GREY,
    SCHEME_IDS,
    SCHEME_UNIVERSAL_BLUE,
    TILE_OPTIONS,
    RadarSnapshot,
    basemap_cover,
    clamp_zoom,
    home_offset,
    parse_index,
    radar_tile_url,
    rounded_location,
    select_frames,
    stitch_basemap,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class RadarSource:
    """A radar tile server with a RainViewer-style index."""

    index_url: str
    scheme: str  # how its tiles encode intensity (``radar_tiles.SCHEME_IDS``)


SOURCES: dict[str, RadarSource] = {
    # Greyscale tiles carry dBZ exactly
    "librewxr": RadarSource("https://api.librewxr.net/public/weather-maps.json", SCHEME_GREY),
    # The free tier serves only the Universal Blue colours
    "rainviewer": RadarSource(
        "https://api.rainviewer.com/public/weather-maps.json", SCHEME_UNIVERSAL_BLUE
    ),
}
DEFAULT_SOURCE = "librewxr"

_ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/{service}/MapServer/tile/{{z}}/{{y}}/{{x}}"
_DARK_LABELS = _ESRI.format(service="Canvas/World_Dark_Gray_Reference")


@dataclass(frozen=True)
class MapStyle:
    """Basemap layers: a base under the radar, optional place names over it."""

    base_url: str
    labels_url: str | None = None
    # The base is dimmed and desaturated so the radar stays readable
    brightness: float = 1.0
    saturation: float = 1.0
    # Keep the tiles on disk per their caching headers (map_tile_cache)
    persist: bool = False


MAP_STYLES: dict[str, MapStyle] = {
    "dark": MapStyle(_ESRI.format(service="Canvas/World_Dark_Gray_Base"), _DARK_LABELS),
    "satellite": MapStyle(
        _ESRI.format(service="World_Imagery"), _DARK_LABELS, brightness=0.55, saturation=0.6
    ),
    # OpenStreetMap's tile policy: https://operations.osmfoundation.org/policies/tiles/
    "streets": MapStyle(
        "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        brightness=0.45,
        saturation=0.25,
        persist=True,
    ),
}
DEFAULT_STYLE = "dark"

# Largest body accepted (index or tile); real radar tiles are under 110 KB.
MAX_BODY_BYTES = 512 * 1024
# Upper bound, in seconds, for one request (callers wait less: see async_get)
FETCH_TIMEOUT = 20
# A new frame is published every 600 s; the index is stale once its newest
# frame is this old.
INDEX_STALE_AFTER = 660
INDEX_MIN_INTERVAL = 120
INDEX_RETRY = 60
TILE_RETRY = 60
BASEMAP_RETRY = 5 * 60
# Locations nothing asked for in this long are dropped. Beyond
# MAX_LOCATIONS, the least recently used IDLE ones go too (the preview feeds
# every half-typed coordinate) — never one refreshing, nor one asked for in
# the last IN_USE_SECONDS (a display showing it), so a busy cache can't
# thrash or evict what a device shows.
UNUSED_EVICT_SECONDS = 15 * 60
IN_USE_SECONDS = 5 * 60
MAX_LOCATIONS = 8
# How long a caller waits for a refresh when it gives no deadline; with a
# snapshot already in hand it waits at most CACHED_WAIT and shows that.
DEFAULT_WAIT = 10.0
CACHED_WAIT = 1.0

DATA_RADAR: HassKey[RadarCache] = HassKey("geekmagic_radar")
# A stable User-Agent naming the app, with a contact URL
USER_AGENT = "GeekMagic-HACS/{version} (+https://github.com/adrienbrault/geekmagic-hacs)"


def tile_cache_dir(hass: HomeAssistant) -> Path:
    """Where persisted map tiles live, beside the integration's stores."""
    return Path(hass.config.path(STORAGE_DIR, f"{DOMAIN}.map_tiles"))


def _monotonic() -> float:
    return time.monotonic()


def _wall() -> float:
    return time.time()


class RadarFetchError(Exception):
    """A request that returned no usable body."""


class RadarGoneError(RadarFetchError):
    """HTTP 410: the frame's path left RainViewer's index."""


# (source, map style, lat, lon, radar zoom) of a requested location, lat/lon
# to 4 decimals
_LocationKey = tuple[str, str, float, float, int]
# (source, frame path, rounded lat, rounded lon, zoom)
_TileKey = tuple[str, str, float, float, int]


@dataclass
class _Index:
    """One source's index and when it was fetched."""

    frames: tuple[str, list[tuple[int, str]]] | None = None
    fetched_at: float | None = None
    retry_at: float = 0.0
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


@dataclass
class _Location:
    last_used: float = 0.0
    max_count: int = 1
    base: Image.Image | None = None
    labels: Image.Image | None = None
    basemap_retry_at: float = 0.0
    # Wall clock: a persisted layer's tiles expire then (rebuilt from the
    # disk cache, revalidating what expired); None when nothing expires
    basemap_expires_at: float | None = None
    task: asyncio.Task[None] | None = None
    # Failures of the running refresh log at DEBUG only while every caller
    # waiting on it is quiet (the panel preview)
    quiet: bool = False
    # frame count -> (what it was built from, the snapshot)
    snapshots: dict[int, tuple[tuple, RadarSnapshot]] = field(default_factory=dict)

    @property
    def refreshing(self) -> bool:
        return self.task is not None and not self.task.done()


class RadarCache:
    """RainViewer index, radar tiles and basemaps, shared by every display."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize an empty cache."""
        self._hass = hass
        self._indexes: dict[str, _Index] = {name: _Index() for name in SOURCES}
        self._tiles: dict[_TileKey, bytes] = {}
        self._tile_retry_at: dict[_TileKey, float] = {}
        self._locations: dict[_LocationKey, _Location] = {}
        self._warned: set[str] = set()
        self._headers: dict[str, str] | None = None
        self.tile_dir = tile_cache_dir(hass)

    # --- public -------------------------------------------------------------

    async def async_get(
        self,
        lat: float,
        lon: float,
        zoom: int,
        count: int,
        *,
        source: str = DEFAULT_SOURCE,
        style: str = DEFAULT_STYLE,
        wait: float | None = None,
        quiet: bool = False,
    ) -> RadarSnapshot | None:
        """The latest snapshot of ``count`` frames around lat/lon, or None.

        ``source`` (``SOURCES``) and ``style`` (``MAP_STYLES``) fall back to
        the defaults when unknown. Starts (or joins) the location's refresh
        when something is due and waits for it at most ``wait`` seconds —
        at most ``CACHED_WAIT`` when a snapshot is already cached, so a hung
        server never stalls a display that has something to show. Past
        that, what is cached is returned and the refresh carries on in the
        background. The same snapshot object is returned while nothing
        changed. Never raises.
        """
        try:
            source = source if source in SOURCES else DEFAULT_SOURCE
            style = style if style in MAP_STYLES else DEFAULT_STYLE
            zoom = clamp_zoom(zoom)
            key: _LocationKey = (source, style, round(lat, 4), round(lon, 4), zoom)
            now = _monotonic()
            loc = self._locations.get(key)
            if loc is None:
                loc = self._locations[key] = _Location()
            loc.last_used = now
            loc.max_count = max(loc.max_count, count)
            if loc.refreshing:
                loc.quiet = loc.quiet and quiet
            elif self._refresh_due(key, loc, now):
                loc.quiet = quiet
                loc.task = self._hass.async_create_background_task(
                    self._async_refresh(key, loc), f"geekmagic radar {source} {zoom}"
                )
            if loc.task is not None and loc.refreshing:
                timeout = DEFAULT_WAIT if wait is None else wait
                if count in loc.snapshots:
                    timeout = min(timeout, CACHED_WAIT)
                await asyncio.wait({loc.task}, timeout=timeout)
            self._evict(_monotonic())
            return self._snapshot(key, loc, count)
        except Exception as err:  # never cost the frame
            self._log_failure("radar", quiet, "Rain radar failed: %s", err)
            return None

    def invalidate(self) -> None:
        """Make the indexes (and failed tiles/basemaps) refetch on the next request."""
        for index in self._indexes.values():
            index.fetched_at = None
            index.retry_at = 0.0
        self._tile_retry_at.clear()
        for loc in self._locations.values():
            loc.basemap_retry_at = 0.0

    # --- what is due ----------------------------------------------------------

    def _index_due(self, source: str, now: float) -> bool:
        index = self._indexes[source]
        if now < index.retry_at:
            return False
        if index.frames is None or index.fetched_at is None:
            return True
        if now - index.fetched_at < INDEX_MIN_INTERVAL:
            return False
        newest = index.frames[1][-1][0]
        return _wall() >= newest + INDEX_STALE_AFTER

    def _missing_tiles(
        self, key: _LocationKey, count: int, now: float
    ) -> list[tuple[_TileKey, str]]:
        """(tile key, url) of the selected frames not fetched yet nor failing."""
        source, _, lat, lon, zoom = key
        index = self._indexes[source].frames
        if index is None:
            return []
        host, frames = index
        rlat, rlon = rounded_location(lat, lon)
        scheme_name = SOURCES[source].scheme
        scheme = SCHEME_IDS[scheme_name]
        options = TILE_OPTIONS[scheme_name]
        missing = []
        for _, path in select_frames(frames, count):
            tile_key = (source, path, rlat, rlon, zoom)
            if tile_key in self._tiles or now < self._tile_retry_at.get(tile_key, 0.0):
                continue
            missing.append(
                (
                    tile_key,
                    radar_tile_url(host, path, lat, lon, zoom, scheme=scheme, options=options),
                )
            )
        return missing

    @staticmethod
    def _basemap_expired(loc: _Location) -> bool:
        return loc.basemap_expires_at is not None and _wall() >= loc.basemap_expires_at

    def _basemap_due(self, key: _LocationKey, loc: _Location, now: float) -> bool:
        style = MAP_STYLES[key[1]]
        missing = loc.base is None or (style.labels_url is not None and loc.labels is None)
        return (missing or self._basemap_expired(loc)) and now >= loc.basemap_retry_at

    def _refresh_due(self, key: _LocationKey, loc: _Location, now: float) -> bool:
        return (
            self._index_due(key[0], now)
            or bool(self._missing_tiles(key, loc.max_count, now))
            or self._basemap_due(key, loc, now)
        )

    # --- fetching -----------------------------------------------------------

    async def _async_refresh(self, key: _LocationKey, loc: _Location) -> None:
        source = key[0]
        try:
            if self._index_due(source, _monotonic()):
                await self._async_refresh_index(source, loc)
            if await self._async_fetch_tiles(key, loc):
                # A path rotated out under us: the index is newer than ours
                await self._async_refresh_index(source, loc, force=True)
                await self._async_fetch_tiles(key, loc)
            if self._basemap_due(key, loc, _monotonic()):
                await self._async_fetch_basemap(key, loc)
        except Exception as err:
            self._log_failure("radar", loc.quiet, "Rain radar refresh failed: %s", err)

    async def _async_user_agent(self) -> dict[str, str]:
        """The User-Agent header, with this integration's version."""
        if self._headers is None:
            try:
                integration = await async_get_integration(self._hass, DOMAIN)
                version = str(integration.version or "") or "unknown"
            except Exception:  # never cost a fetch
                version = "unknown"
            self._headers = {"User-Agent": USER_AGENT.format(version=version)}
        return self._headers

    async def _async_request(
        self, url: str, headers: dict[str, str] | None = None
    ) -> tuple[int, bytes, CIMultiDict[str]]:
        """``(status, body, headers)`` of a 200, or of a 304 to a conditional request."""
        session = async_get_clientsession(self._hass)
        request_headers = {**await self._async_user_agent(), **(headers or {})}
        async with session.get(
            url, headers=request_headers, timeout=ClientTimeout(total=FETCH_TIMEOUT)
        ) as response:
            if response.status == 410:
                raise RadarGoneError("HTTP 410")
            if response.status == 304 and headers:
                return 304, b"", CIMultiDict(response.headers)
            if response.status != 200:
                raise RadarFetchError(f"HTTP {response.status}")
            # The cap holds on the bytes received, whatever Content-Length says
            data = bytearray()
            async for chunk in response.content.iter_chunked(64 * 1024):
                data += chunk
                if len(data) > MAX_BODY_BYTES:
                    raise RadarFetchError(f"larger than {MAX_BODY_BYTES} bytes")
            return 200, bytes(data), CIMultiDict(response.headers)

    async def _async_download(self, url: str) -> bytes:
        return (await self._async_request(url))[1]

    async def _async_refresh_index(
        self, source: str, loc: _Location, *, force: bool = False
    ) -> None:
        index = self._indexes[source]
        async with index.lock:
            # Another location's refresh may have fetched it meanwhile
            if not force and not self._index_due(source, _monotonic()):
                return
            try:
                body = await self._async_download(SOURCES[source].index_url)
                frames = _parse_index_body(body)
            except Exception as err:
                index.retry_at = _monotonic() + INDEX_RETRY
                self._log_failure(
                    "index",
                    loc.quiet,
                    "Failed to fetch the %s radar index: %s",
                    source,
                    _reason(err),
                )
                return
            index.frames = frames
            index.fetched_at = _monotonic()
            index.retry_at = 0.0
            self._warned.discard("index")
            # Tiles of frames that left the index are never shown again
            paths = {path for _, path in frames[1]}
            for tile_key in [k for k in self._tiles if k[0] == source and k[1] not in paths]:
                del self._tiles[tile_key]
            for tile_key in [
                k for k in self._tile_retry_at if k[0] == source and k[1] not in paths
            ]:
                del self._tile_retry_at[tile_key]
            _LOGGER.debug("Fetched the %s radar index: %d frames", source, len(frames[1]))

    async def _async_fetch_tiles(self, key: _LocationKey, loc: _Location) -> bool:
        """Fetch the missing radar tiles; True when one answered 410."""
        missing = self._missing_tiles(key, loc.max_count, _monotonic())
        if not missing:
            return False
        results = await asyncio.gather(
            *(self._async_download(url) for _, url in missing), return_exceptions=True
        )
        gone = False
        for (tile_key, url), result in zip(missing, results, strict=True):
            if isinstance(result, bytes):
                self._tiles[tile_key] = result
                self._tile_retry_at.pop(tile_key, None)
                self._warned.discard("tiles")
                continue
            self._tile_retry_at[tile_key] = _monotonic() + TILE_RETRY
            if isinstance(result, RadarGoneError):
                # Routine: the path rotated out; the index refetch handles it
                gone = True
                _LOGGER.debug("Radar tile %s is gone (410)", url)
                continue
            self._log_failure(
                "tiles", loc.quiet, "Failed to fetch radar tile %s: %s", url, _reason(result)
            )
        return gone

    async def _async_persisted_tile(
        self, key: map_tile_cache.TileKey, url: str
    ) -> tuple[bytes, float]:
        """A tile through the disk cache, and until when it may be used as is.

        Fresh on disk: no request. Expired: a conditional request (304
        keeps the bytes). A failed request falls back to the cached tile
        while its server allows (stale-if-error), to be tried again after
        ``BASEMAP_RETRY``.
        """
        hass = self._hass
        cached = await hass.async_add_executor_job(map_tile_cache.read, self.tile_dir, key, url)
        if cached is not None and cached.is_fresh(_wall()):
            return cached.data, cached.fresh_until
        try:
            status, body, headers = await self._async_request(
                url, cached.conditional_headers() if cached is not None else None
            )
        except Exception:
            if cached is not None and cached.usable_on_error(_wall()):
                return cached.data, _wall() + BASEMAP_RETRY
            raise
        fresh_until, stale_until = map_tile_cache.freshness(headers, _wall())
        if status == 304 and cached is not None:
            tile = replace(
                cached,
                etag=headers.get("ETag") or cached.etag,
                last_modified=headers.get("Last-Modified") or cached.last_modified,
                fresh_until=fresh_until,
                stale_until=stale_until,
            )
        else:
            tile = map_tile_cache.CachedTile(
                url=url,
                data=body,
                etag=headers.get("ETag"),
                last_modified=headers.get("Last-Modified"),
                fresh_until=fresh_until,
                stale_until=stale_until,
            )
        await hass.async_add_executor_job(map_tile_cache.write, self.tile_dir, key, tile)
        return tile.data, tile.fresh_until

    async def _async_fetch_layer(
        self,
        url: str,
        zoom: int,
        cover: list,
        style: MapStyle | None = None,
        persist_as: str | None = None,
    ) -> tuple[Image.Image, float | None]:
        """A stitched layer, and until when its tiles are fresh (persisted layers only).

        ``persist_as``: the disk cache's name for the layer, or None to
        download every tile.
        """
        fresh_until: float | None = None
        if persist_as is None:
            bodies = await asyncio.gather(
                *(self._async_download(url.format(z=zoom, x=x, y=y)) for x, y, _, _ in cover)
            )
        else:
            results = await asyncio.gather(
                *(
                    self._async_persisted_tile(
                        (persist_as, zoom, x, y), url.format(z=zoom, x=x, y=y)
                    )
                    for x, y, _, _ in cover
                )
            )
            bodies = [body for body, _ in results]
            fresh_until = min((until for _, until in results), default=None)
            await self._hass.async_add_executor_job(map_tile_cache.evict, self.tile_dir)
        tiles = [(left, top, body) for (_, _, left, top), body in zip(cover, bodies, strict=True)]
        image = await self._hass.async_add_executor_job(_stitch, tiles, style)
        return image, fresh_until

    async def _async_fetch_basemap(self, key: _LocationKey, loc: _Location) -> None:
        """Fetch whichever basemap layer is missing or expired; each one is kept as it arrives.

        A rebuilt layer that looks the same keeps the old image, so the
        snapshot (and everything drawn from it) stays as it is.
        """
        _, style_name, lat, lon, zoom = key
        style = MAP_STYLES[style_name]
        cover = basemap_cover(lat, lon, zoom + 1, REGION_PX, REGION_PX)
        failure: BaseException | None = None
        expired = self._basemap_expired(loc)
        expiries: list[float] = []
        layers = [("base", style.base_url, style)]
        if style.labels_url is not None:
            layers.append(("labels", style.labels_url, None))
        for attr, url, effect in layers:
            current: Image.Image | None = getattr(loc, attr)
            if current is not None and not expired:
                continue
            persist_as = f"{style_name}-{attr}" if style.persist else None
            try:
                image, fresh_until = await self._async_fetch_layer(
                    url, zoom + 1, cover, effect, persist_as
                )
            except Exception as err:
                failure = err
                continue
            if current is None or image.tobytes() != current.tobytes():
                setattr(loc, attr, image)
            if fresh_until is not None:
                expiries.append(fresh_until)
        if expiries:
            loc.basemap_expires_at = min(expiries)
        if failure is not None:
            loc.basemap_retry_at = _monotonic() + BASEMAP_RETRY
            self._log_failure(
                "basemap", loc.quiet, "Failed to fetch the radar basemap: %s", _reason(failure)
            )
            return
        self._warned.discard("basemap")
        _LOGGER.debug("Stitched the %s radar basemap from %d tiles", style_name, len(cover))

    # --- snapshots ----------------------------------------------------------

    def _snapshot(self, key: _LocationKey, loc: _Location, count: int) -> RadarSnapshot | None:
        """The snapshot of what is cached; the previous one while nothing better is.

        A new snapshot needs the newest frame of the index: until its tile
        is in hand (or while it fails), the previous snapshot stays rather
        than stepping back in time.
        """
        previous = loc.snapshots.get(count)
        source, _, lat, lon, zoom = key
        index = self._indexes[source].frames
        if index is None:
            return previous[1] if previous else None
        rlat, rlon = rounded_location(lat, lon)
        selected = select_frames(index[1], count)
        frames = [
            (stamp, path, self._tiles[(source, path, rlat, rlon, zoom)])
            for stamp, path in selected
            if (source, path, rlat, rlon, zoom) in self._tiles
        ]
        if not frames or (previous is not None and frames[-1][0] != selected[-1][0]):
            return previous[1] if previous else None
        built_from = (
            tuple((stamp, path) for stamp, path, _ in frames),
            id(loc.base),
            id(loc.labels),
        )
        if previous is not None and previous[0] == built_from:
            return previous[1]
        snapshot = RadarSnapshot(
            [(stamp, data) for stamp, _, data in frames],
            home_offset(lat, lon, zoom),
            loc.base,
            loc.labels,
            SOURCES[source].scheme,
        )
        loc.snapshots[count] = (built_from, snapshot)
        return snapshot

    def _evict(self, now: float) -> None:
        def idle(loc: _Location) -> bool:
            return not loc.refreshing and now - loc.last_used > IN_USE_SECONDS

        for k in [
            k
            for k, loc in self._locations.items()
            if not loc.refreshing and now - loc.last_used > UNUSED_EVICT_SECONDS
        ]:
            del self._locations[k]
        excess = len(self._locations) - MAX_LOCATIONS
        if excess > 0:
            candidates = sorted(
                (k for k, loc in self._locations.items() if idle(loc)),
                key=lambda k: self._locations[k].last_used,
            )
            for k in candidates[:excess]:
                del self._locations[k]
        # Tiles of locations no longer shown
        live = {
            (source, *rounded_location(lat, lon), zoom)
            for source, _, lat, lon, zoom in self._locations
        }
        for tile_key in [k for k in self._tiles if (k[0], *k[2:]) not in live]:
            del self._tiles[tile_key]

    def _log_failure(self, kind: str, quiet: bool, msg: str, *args: object) -> None:
        """WARNING the first time ``kind`` fails since it last worked, then DEBUG."""
        if quiet or kind in self._warned:
            _LOGGER.debug(msg, *args)
            return
        self._warned.add(kind)
        _LOGGER.warning(msg + " (further failures are logged at DEBUG)", *args)


def _stitch(tiles: list[tuple[int, int, bytes]], style: MapStyle | None) -> Image.Image:
    """Stitch basemap tiles, dimmed and desaturated as the style asks (blocking)."""
    image = stitch_basemap(tiles)
    if style is None or (style.brightness == 1.0 and style.saturation == 1.0):
        return image
    alpha = image.getchannel("A")
    rgb = ImageEnhance.Color(image.convert("RGB")).enhance(style.saturation)
    rgb = ImageEnhance.Brightness(rgb).enhance(style.brightness)
    rgb.putalpha(alpha)
    return rgb


def _parse_index_body(body: bytes) -> tuple[str, list[tuple[int, str]]]:
    if (index := parse_index(json.loads(body))) is None:
        msg = "unexpected index format"
        raise RadarFetchError(msg)
    return index


def _reason(err: BaseException) -> str:
    return str(err) or type(err).__name__


def get_radar_cache(hass: HomeAssistant) -> RadarCache:
    """The HA-wide radar cache, created on first use."""
    if (cache := hass.data.get(DATA_RADAR)) is None:
        cache = hass.data[DATA_RADAR] = RadarCache(hass)
    return cache
