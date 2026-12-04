"""The HA-wide radar cache: what it fetches, how often, and what it serves on errors."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from dataclasses import replace
from io import BytesIO
from unittest.mock import patch

import pytest
from homeassistant.loader import async_get_integration
from PIL import Image
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.geekmagic import map_tile_cache, radar_source
from custom_components.geekmagic.const import DOMAIN
from custom_components.geekmagic.radar_source import (
    CACHED_WAIT,
    IN_USE_SECONDS,
    INDEX_MIN_INTERVAL,
    INDEX_RETRY,
    INDEX_STALE_AFTER,
    MAP_STYLES,
    MAX_BODY_BYTES,
    MAX_LOCATIONS,
    SOURCES,
    UNUSED_EVICT_SECONDS,
    RadarCache,
    get_radar_cache,
)
from custom_components.geekmagic.radar_tiles import MAX_RADAR_ZOOM, REGION_PX, basemap_cover
from custom_components.geekmagic.widgets import radar as widget_radar
from custom_components.geekmagic.widgets.radar import MAP_CREDITS, RadarWidget

INDEX_URL = SOURCES["librewxr"].index_url
RAINVIEWER_INDEX_URL = SOURCES["rainviewer"].index_url
OSM_RE = re.compile(r"^https://tile\.openstreetmap\.org/")
LAT, LON = 50.0, 8.0
HOST = "https://tilecache.example"
NEWEST = 1_736_937_000
TILE_RE = re.compile(r"^https://tilecache\.example/")


def _png(size: tuple[int, int], color=(0, 98, 149, 255)) -> bytes:
    buf = BytesIO()
    Image.new("RGBA", size, color).save(buf, format="PNG")
    return buf.getvalue()


TILE = _png((512, 512))
BASEMAP_TILE = _png((256, 256), (40, 40, 40, 255))


def _index(newest: int = NEWEST, frames: int = 13) -> dict:
    return {
        "version": "2.0",
        "host": HOST,
        "radar": {
            "past": [
                {"time": newest - 600 * i, "path": f"/v2/radar/p{newest - 600 * i}"}
                for i in range(frames - 1, -1, -1)
            ],
            "nowcast": [],
        },
    }


class FakeClock:
    """Monotonic and wall clocks of radar_source, advanced by hand."""

    def __init__(self) -> None:
        self.mono = 1000.0
        self.wall = NEWEST + 60.0

    def advance(self, seconds: float) -> None:
        self.mono += seconds
        self.wall += seconds


@pytest.fixture(autouse=True)
async def loaded_integration(hass):
    """The integration as Home Assistant has loaded it before any fetch.

    Requests name its version, read through the loader, whose first load
    of a custom integration warns; in Home Assistant that happened at
    setup, long before a radar fetch.
    """
    await async_get_integration(hass, DOMAIN)


@pytest.fixture
def clock():
    fake = FakeClock()
    with (
        patch.object(radar_source, "_monotonic", lambda: fake.mono),
        patch.object(radar_source, "_wall", lambda: fake.wall),
    ):
        yield fake


def _serve(
    aioclient_mock, *, index=None, index_status=200, tile=TILE, tile_status=200, map_status=200
) -> None:
    aioclient_mock.clear_requests()
    aioclient_mock.get(INDEX_URL, json=index or _index(), status=index_status)
    aioclient_mock.get(TILE_RE, content=tile, status=tile_status)
    aioclient_mock.get(OSM_RE, content=BASEMAP_TILE, status=map_status)


def _calls(aioclient_mock, kind: str) -> list[str]:
    urls = [str(call[1]) for call in aioclient_mock.mock_calls]
    if kind == "index":
        return [u for u in urls if u == INDEX_URL]
    if kind == "tiles":
        return [u for u in urls if TILE_RE.match(u)]
    return [u for u in urls if OSM_RE.match(u)]


async def _get(hass, count: int = 7, **kwargs):
    lat = kwargs.pop("lat", LAT)
    lon = kwargs.pop("lon", LON)
    return await get_radar_cache(hass).async_get(lat, lon, 7, count, wait=5, **kwargs)


async def test_fetches_index_tiles_and_basemap_once(hass, aioclient_mock, clock):
    _serve(aioclient_mock)
    snapshot = await _get(hass)
    assert snapshot is not None
    # Every frame of the last hour (10 minutes apart)
    assert snapshot.times == tuple(NEWEST - 600 * k for k in range(6, -1, -1))
    assert snapshot.base is not None
    assert len(_calls(aioclient_mock, "index")) == 1
    assert len(_calls(aioclient_mock, "tiles")) == 7
    # The map one level deeper than the radar
    assert len(_calls(aioclient_mock, "map")) == len(
        basemap_cover(LAT, LON, 8, REGION_PX, REGION_PX)
    )
    assert all(
        url.startswith("https://tile.openstreetmap.org/8/") for url in _calls(aioclient_mock, "map")
    )

    # A second display (or the preview) of the same place shares everything
    clock.advance(30)
    again = await _get(hass)
    assert again is snapshot
    assert len(aioclient_mock.mock_calls) == 7 + 1 + len(_calls(aioclient_mock, "map"))

    # A shorter history needs no new tile: it is a subset
    one_hour = await _get(hass, count=4)
    assert one_hour is not None
    assert one_hour.times == snapshot.times[-4:]
    assert len(_calls(aioclient_mock, "tiles")) == 7


async def test_index_refetched_only_when_a_new_frame_is_due(hass, aioclient_mock, clock):
    _serve(aioclient_mock)
    await _get(hass)
    # The newest frame is not old enough yet
    clock.advance(INDEX_MIN_INTERVAL + 10)
    await _get(hass)
    assert len(_calls(aioclient_mock, "index")) == 1

    clock.wall = NEWEST + INDEX_STALE_AFTER + 1
    newer = _index(NEWEST + 600)
    _serve(aioclient_mock, index=newer)
    snapshot = await _get(hass)
    assert len(_calls(aioclient_mock, "index")) == 1
    # Only the new frame: the others are already in hand
    assert len(_calls(aioclient_mock, "tiles")) == 1
    assert snapshot is not None
    assert snapshot.times[-1] == NEWEST + 600

    # Never more often than INDEX_MIN_INTERVAL, however stale
    clock.wall += 3600
    _serve(aioclient_mock, index=newer)
    await _get(hass)
    assert _calls(aioclient_mock, "index") == []


async def test_tiles_are_fetched_once_per_path(hass, aioclient_mock, clock):
    _serve(aioclient_mock)
    await _get(hass)
    clock.wall = NEWEST + 600 + INDEX_STALE_AFTER + 1
    clock.advance(INDEX_MIN_INTERVAL)
    _serve(aioclient_mock, index=_index(NEWEST + 1200))
    snapshot = await _get(hass)
    tiles = _calls(aioclient_mock, "tiles")
    assert len(tiles) == 2
    assert f"/v2/radar/p{NEWEST + 1200}/" in tiles[-1]
    assert snapshot is not None
    assert snapshot.times[-1] == NEWEST + 1200
    cache = get_radar_cache(hass)
    assert all(key[1] != f"/v2/radar/p{NEWEST - 7200}" for key in cache._tiles)


async def test_urls_carry_rounded_coordinates(hass, aioclient_mock, clock):
    _serve(aioclient_mock)
    snapshot = await _get(hass, lat=50.04321, lon=8.06789)
    assert snapshot is not None
    tiles = _calls(aioclient_mock, "tiles")
    assert tiles
    # LibreWXR's greyscale scheme (0) carries dBZ exactly
    # (smoothed, without snow flags)
    assert all("/512/7/50.0/8.1/0/1_0.png" in url for url in tiles)
    assert not any("50.04" in url or "8.06" in url for url in aioclient_mock_urls(aioclient_mock))
    # Home is off-centre in the tile, so the crop is shifted
    assert snapshot.offset[0] < 0
    assert snapshot.offset[1] < 0


def aioclient_mock_urls(aioclient_mock) -> list[str]:
    return [str(call[1]) for call in aioclient_mock.mock_calls]


async def test_stale_on_error_with_backoff_and_one_warning(hass, aioclient_mock, clock, caplog):
    _serve(aioclient_mock)
    snapshot = await _get(hass)
    clock.wall = NEWEST + INDEX_STALE_AFTER + 1
    clock.advance(INDEX_MIN_INTERVAL)
    _serve(aioclient_mock, index_status=500)
    with caplog.at_level(logging.DEBUG, logger=radar_source.__name__):
        assert await _get(hass) is snapshot
        # Not retried before INDEX_RETRY
        clock.advance(INDEX_RETRY / 2)
        assert await _get(hass) is snapshot
        assert len(_calls(aioclient_mock, "index")) == 1
        clock.advance(INDEX_RETRY)
        assert await _get(hass) is snapshot
        assert len(_calls(aioclient_mock, "index")) == 2
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "librewxr radar index" in warnings[0].getMessage()


async def test_quiet_never_warns(hass, aioclient_mock, clock, caplog):
    _serve(aioclient_mock, index_status=500)
    with caplog.at_level(logging.DEBUG, logger=radar_source.__name__):
        assert await _get(hass, quiet=True) is None
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


async def test_gone_tile_refetches_the_index_once(hass, aioclient_mock, clock):
    """A 410 means the paths rotated: the index is fetched again, once."""
    rotated = _index(NEWEST)
    for frame in rotated["radar"]["past"]:
        frame["path"] += "r"
    indexes = iter([_index(), rotated, rotated])

    async def index(method, url, data):
        return AiohttpClientMockResponse(method, url, json=next(indexes))

    aioclient_mock.get(INDEX_URL, side_effect=index)
    aioclient_mock.get(re.compile(r"^https://tilecache\.example/v2/radar/p\d+/"), status=410)
    aioclient_mock.get(TILE_RE, content=TILE)
    aioclient_mock.get(OSM_RE, content=BASEMAP_TILE)
    snapshot = await _get(hass)
    assert snapshot is not None
    assert len(snapshot.frames) == 7
    assert len(_calls(aioclient_mock, "index")) == 2
    assert len(_calls(aioclient_mock, "tiles")) == 14


async def test_gone_tiles_of_an_unchanged_index_are_not_hammered(
    hass, aioclient_mock, clock, caplog
):
    _serve(aioclient_mock, tile_status=410)
    with caplog.at_level(logging.DEBUG, logger=radar_source.__name__):
        assert await _get(hass) is None
    # Routine rotation: DEBUG, not WARNING
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(_calls(aioclient_mock, "index")) == 2
    assert len(_calls(aioclient_mock, "tiles")) == 7
    await _get(hass)
    assert len(_calls(aioclient_mock, "tiles")) == 7


async def test_oversized_bodies_are_rejected(hass, aioclient_mock, clock):
    _serve(aioclient_mock, tile=b"\0" * (MAX_BODY_BYTES + 1))
    assert await _get(hass) is None
    cache = get_radar_cache(hass)
    assert not cache._tiles


async def test_basemap_failure_still_yields_a_snapshot(hass, aioclient_mock, clock):
    _serve(aioclient_mock, map_status=503)
    snapshot = await _get(hass)
    assert snapshot is not None
    assert snapshot.base is None
    assert len(snapshot.frames) == 7
    map_calls = len(_calls(aioclient_mock, "map"))
    # Retried after five minutes, not on every frame
    clock.advance(60)
    _serve(aioclient_mock)
    await _get(hass)
    assert _calls(aioclient_mock, "map") == []
    clock.advance(5 * 60)
    with_map = await _get(hass)
    assert with_map is not None
    assert with_map.base is not None
    assert map_calls


async def test_slow_server_neither_raises_nor_holds_the_frame(hass, aioclient_mock, clock):
    never = asyncio.Event()

    async def hang(method, url, data):
        await never.wait()

    aioclient_mock.get(INDEX_URL, side_effect=hang)
    start = time.monotonic()
    result = await get_radar_cache(hass).async_get(LAT, LON, 7, 7, wait=0.05)
    assert result is None
    assert time.monotonic() - start < 2
    # A second caller joins the pending refresh rather than starting another
    await get_radar_cache(hass).async_get(LAT, LON, 7, 7, wait=0.05)
    assert len(_calls(aioclient_mock, "index")) == 1


async def test_idle_locations_are_evicted_beyond_the_cap(hass, aioclient_mock, clock):
    _serve(aioclient_mock)
    for i in range(MAX_LOCATIONS + 1):
        await _get(hass, lat=40.0 + i, lon=2.0)
        clock.advance(1)
    cache = get_radar_cache(hass)
    # All in use (asked for within IN_USE_SECONDS): none is dropped yet
    assert len(cache._locations) == MAX_LOCATIONS + 1

    clock.advance(IN_USE_SECONDS + 1)
    await _get(hass, lat=60.0, lon=2.0)
    assert len(cache._locations) == MAX_LOCATIONS
    # The least recently used idle ones went, with their tiles
    assert ("librewxr", "streets", 40.0, 2.0, 7) not in cache._locations
    assert ("librewxr", "streets", 41.0, 2.0, 7) not in cache._locations
    assert all(key[1] not in (40.0, 41.0) for key in cache._tiles)

    clock.advance(UNUSED_EVICT_SECONDS + 1)
    await _get(hass, lat=61.0, lon=2.0)
    assert list(cache._locations) == [("librewxr", "streets", 61.0, 2.0, 7)]


async def test_more_live_locations_than_the_cap_do_not_refetch(hass, aioclient_mock, clock):
    """Displays showing more places than the cap don't thrash the cache."""
    _serve(aioclient_mock)
    places = [(40.0 + i, 2.0) for i in range(MAX_LOCATIONS + 3)]
    for lat, lon in places:
        await _get(hass, lat=lat, lon=lon)
    calls = len(aioclient_mock.mock_calls)
    for _ in range(3):  # three display cycles, 10 s apart
        clock.advance(10)
        for lat, lon in places:
            assert await _get(hass, lat=lat, lon=lon) is not None
    assert len(aioclient_mock.mock_calls) == calls


async def test_preview_coordinates_cannot_evict_a_shown_location(hass, aioclient_mock, clock):
    _serve(aioclient_mock)
    shown = await _get(hass)
    for i in range(3 * MAX_LOCATIONS):  # the editor, one keystroke at a time
        await _get(hass, lat=10.0 + i / 10, lon=2.0, quiet=True)
        clock.advance(1)
    calls = len(aioclient_mock.mock_calls)
    assert await _get(hass) is shown
    assert len(aioclient_mock.mock_calls) == calls


async def test_one_refresh_task_per_location(hass, aioclient_mock, clock):
    """A location whose refresh hangs is never evicted, so never fetched twice."""
    never = asyncio.Event()

    async def hang(method, url, data):
        await never.wait()

    aioclient_mock.get(INDEX_URL, json=_index())
    aioclient_mock.get(re.compile(r"/512/7/70\.0/2\.0/"), side_effect=hang)
    aioclient_mock.get(TILE_RE, content=TILE)
    aioclient_mock.get(OSM_RE, content=BASEMAP_TILE)
    cache = get_radar_cache(hass)
    await cache.async_get(70.0, 2.0, 7, 7, wait=0.05)
    clock.advance(UNUSED_EVICT_SECONDS + 1)
    for i in range(MAX_LOCATIONS + 2):
        await _get(hass, lat=40.0 + i, lon=2.0)
    assert ("librewxr", "streets", 70.0, 2.0, 7) in cache._locations
    await cache.async_get(70.0, 2.0, 7, 7, wait=0.05)
    hung = [u for u in _calls(aioclient_mock, "tiles") if "/70.0/2.0/" in u]
    assert len(hung) == 7


async def test_a_hung_refresh_does_not_stall_a_cached_location(hass, aioclient_mock, clock):
    _serve(aioclient_mock)
    snapshot = await _get(hass)
    never = asyncio.Event()

    async def hang(method, url, data):
        await never.wait()

    aioclient_mock.clear_requests()
    aioclient_mock.get(INDEX_URL, side_effect=hang)
    clock.wall = NEWEST + INDEX_STALE_AFTER + 1
    clock.advance(INDEX_MIN_INTERVAL)
    start = time.monotonic()
    assert await get_radar_cache(hass).async_get(LAT, LON, 7, 7, wait=10) is snapshot
    assert time.monotonic() - start < CACHED_WAIT + 0.5
    assert len(_calls(aioclient_mock, "index")) == 1


async def test_newest_frame_never_steps_back(hass, aioclient_mock, clock):
    """Until the new newest tile is in hand, the previous snapshot stays."""
    _serve(aioclient_mock)
    snapshot = await _get(hass)
    clock.wall = NEWEST + 1200 + INDEX_STALE_AFTER + 1
    clock.advance(INDEX_MIN_INTERVAL)
    aioclient_mock.clear_requests()
    aioclient_mock.get(INDEX_URL, json=_index(NEWEST + 1200))
    aioclient_mock.get(re.compile(rf"/p{NEWEST + 1200}/"), status=503)
    aioclient_mock.get(TILE_RE, content=TILE)
    assert await _get(hass) is snapshot


async def test_a_waiting_display_gets_the_warning_a_preview_started(
    hass, aioclient_mock, clock, caplog
):
    release = asyncio.Event()

    async def slow_failure(method, url, data):
        await release.wait()
        return AiohttpClientMockResponse(method, url, status=500)

    aioclient_mock.get(INDEX_URL, side_effect=slow_failure)
    cache = get_radar_cache(hass)
    with caplog.at_level(logging.DEBUG, logger=radar_source.__name__):
        await cache.async_get(LAT, LON, 7, 7, wait=0.01, quiet=True)
        hass.loop.call_later(0.05, release.set)
        await cache.async_get(LAT, LON, 7, 7, wait=5)
    assert [r for r in caplog.records if r.levelno == logging.WARNING]


async def test_invalidate_refetches_the_index(hass, aioclient_mock, clock):
    _serve(aioclient_mock)
    await _get(hass)
    get_radar_cache(hass).invalidate()
    _serve(aioclient_mock)
    await _get(hass)
    assert len(_calls(aioclient_mock, "index")) == 1


async def test_garbage_index_is_a_failure(hass, aioclient_mock, clock):
    aioclient_mock.get(INDEX_URL, text="<html>nope</html>")
    assert await _get(hass) is None


def test_one_cache_per_hass(hass):
    assert get_radar_cache(hass) is get_radar_cache(hass)
    assert isinstance(get_radar_cache(hass), RadarCache)


async def test_rainviewer_has_its_own_index_and_colour_tiles(hass, aioclient_mock, clock):
    aioclient_mock.get(RAINVIEWER_INDEX_URL, json=_index())
    aioclient_mock.get(TILE_RE, content=TILE)
    aioclient_mock.get(OSM_RE, content=BASEMAP_TILE)
    snapshot = await _get(hass, source="rainviewer")
    assert snapshot is not None
    assert snapshot.scheme == "universal_blue"
    urls = aioclient_mock_urls(aioclient_mock)
    assert INDEX_URL not in urls
    tiles = [u for u in urls if TILE_RE.match(u)]
    assert tiles
    assert all(u.endswith("/2/1_1.png") for u in tiles)
    # The other source's location is separate: its own index and tiles
    aioclient_mock.get(INDEX_URL, json=_index())
    other = await _get(hass)
    assert other is not None
    assert other is not snapshot
    assert other.scheme == "grey"


async def test_the_map_is_dimmed_and_not_refetched(hass, aioclient_mock, clock):
    aioclient_mock.get(INDEX_URL, json=_index())
    aioclient_mock.get(TILE_RE, content=TILE)
    aioclient_mock.get(OSM_RE, content=BASEMAP_TILE)
    snapshot = await _get(hass)
    assert snapshot is not None
    assert snapshot.base is not None
    # OSM tiles are dimmed for the radar to read on top
    assert snapshot.base.getpixel((10, 10))[0] < 40
    osm = [u for u in aioclient_mock_urls(aioclient_mock) if OSM_RE.match(u)]
    assert osm
    aioclient_mock.clear_requests()
    aioclient_mock.get(INDEX_URL, json=_index())
    aioclient_mock.get(TILE_RE, content=TILE)
    aioclient_mock.get(OSM_RE, content=BASEMAP_TILE)
    clock.advance(10)
    assert await _get(hass) is snapshot
    assert not aioclient_mock_urls(aioclient_mock)


async def test_unknown_source_and_style_fall_back(hass, aioclient_mock, clock):
    _serve(aioclient_mock)
    snapshot = await _get(hass, source="nope", style="nope")
    assert snapshot is not None
    assert snapshot is await _get(hass)


# --- User-Agent ---------------------------------------------------------------------

USER_AGENT_RE = re.compile(
    r"^GeekMagic-HACS/\d+\.\d+\.\d+\S* \(\+https://github\.com/adrienbrault/geekmagic-hacs\)$"
)


async def test_every_request_names_the_integration(hass, aioclient_mock, clock):
    """OpenStreetMap blocks generic User-Agents; every host gets ours."""
    _serve(aioclient_mock)
    await _get(hass)
    hosts = set()
    for _, url, _, headers in aioclient_mock.mock_calls:
        assert USER_AGENT_RE.match(headers["User-Agent"]), headers
        hosts.add(url.host)
    assert hosts == {"api.librewxr.net", "tilecache.example", "tile.openstreetmap.org"}


# --- OpenStreetMap tiles on disk ----------------------------------------------------

OSM_TILE = _png((256, 256), (90, 120, 160, 255))
OSM_CHANGED = _png((256, 256), (160, 90, 60, 255))
OSM_HEADERS = {
    "Cache-Control": "max-age=90574, stale-while-revalidate=604800, stale-if-error=604800",
    "Age": "17061",
    "ETag": '"ac8f1703e9"',
    "Last-Modified": "Tue, 01 Dec 2026 10:00:00 GMT",
}
# max-age less Age
OSM_FRESH = 90574 - 17061


def _serve_osm(aioclient_mock, *, content=OSM_TILE, status=200, headers=None) -> None:
    aioclient_mock.clear_requests()
    aioclient_mock.get(INDEX_URL, json=_index())
    aioclient_mock.get(TILE_RE, content=TILE)
    aioclient_mock.get(
        OSM_RE, content=content, status=status, headers=OSM_HEADERS if headers is None else headers
    )


def _osm_calls(aioclient_mock) -> list[tuple[str, dict]]:
    return [
        (str(url), headers or {})
        for _, url, _, headers in aioclient_mock.mock_calls
        if OSM_RE.match(str(url))
    ]


async def test_map_tiles_survive_a_restart(hass, aioclient_mock, clock, tile_dir):
    _serve_osm(aioclient_mock)
    before = await _get(hass)
    assert before is not None and before.base is not None
    fetched = _osm_calls(aioclient_mock)
    assert fetched
    # Only map tiles: radar tiles change every frame and stay in memory
    on_disk = list(tile_dir.rglob("*.png"))
    assert len(on_disk) == len(fetched)
    assert {path.relative_to(tile_dir).parts[0] for path in on_disk} == {"streets"}

    # A restart: a new cache, the same disk
    _serve_osm(aioclient_mock)
    restarted = RadarCache(hass)
    after = await restarted.async_get(LAT, LON, 7, 7, wait=5)

    assert after is not None and after.base is not None
    assert not _osm_calls(aioclient_mock)
    assert after.base.tobytes() == before.base.tobytes()


async def test_expired_map_tiles_are_revalidated(hass, aioclient_mock, clock):
    """Past their max-age: conditional requests, and a 304 changes nothing."""
    _serve_osm(aioclient_mock)
    snapshot = await _get(hass)
    count = len(_osm_calls(aioclient_mock))

    # Still fresh: nothing asked
    clock.advance(OSM_FRESH - 60)
    _serve_osm(aioclient_mock)
    assert await _get(hass) is snapshot
    assert not _osm_calls(aioclient_mock)

    clock.advance(120)
    _serve_osm(aioclient_mock, content=b"", status=304)
    again = await _get(hass)

    calls = _osm_calls(aioclient_mock)
    assert len(calls) == count
    for _, headers in calls:
        assert headers["If-None-Match"] == OSM_HEADERS["ETag"]
        assert headers["If-Modified-Since"] == OSM_HEADERS["Last-Modified"]
    # Unchanged tiles: the same basemap, the same snapshot
    assert again is snapshot

    # The 304 renewed them: nothing is asked for another max-age
    clock.advance(OSM_FRESH - 60)
    _serve_osm(aioclient_mock)
    assert await _get(hass) is snapshot
    assert not _osm_calls(aioclient_mock)


async def test_changed_map_tiles_rebuild_the_basemap(hass, aioclient_mock, clock):
    _serve_osm(aioclient_mock)
    snapshot = await _get(hass)
    assert snapshot is not None and snapshot.base is not None

    clock.advance(OSM_FRESH + 60)
    _serve_osm(aioclient_mock, content=OSM_CHANGED)
    changed = await _get(hass)

    assert changed is not None and changed is not snapshot
    assert changed.base is not None
    assert changed.base.tobytes() != snapshot.base.tobytes()


async def test_an_expired_tile_stands_in_when_the_server_fails(hass, aioclient_mock, clock):
    _serve_osm(aioclient_mock)
    snapshot = await _get(hass)
    assert snapshot is not None and snapshot.base is not None

    # After a restart, expired and the server down: the disk copy is used
    # (stale-if-error), and asked for again after BASEMAP_RETRY
    clock.advance(OSM_FRESH + 3600)
    _serve_osm(aioclient_mock, content=b"", status=503)
    restarted = RadarCache(hass)
    after = await restarted.async_get(LAT, LON, 7, 7, wait=5)
    assert after is not None and after.base is not None
    assert after.base.tobytes() == snapshot.base.tobytes()
    assert _osm_calls(aioclient_mock)

    _serve_osm(aioclient_mock, content=b"", status=503)
    clock.advance(60)
    await restarted.async_get(LAT, LON, 7, 7, wait=5)
    assert not _osm_calls(aioclient_mock)
    clock.advance(radar_source.BASEMAP_RETRY)
    await restarted.async_get(LAT, LON, 7, 7, wait=5)
    assert _osm_calls(aioclient_mock)


async def test_without_caching_headers_tiles_keep_seven_days(hass, aioclient_mock, clock):
    _serve_osm(aioclient_mock, headers={})
    snapshot = await _get(hass)

    clock.advance(7 * 24 * 3600 - 60)
    _serve_osm(aioclient_mock)
    assert await _get(hass) is snapshot
    assert not _osm_calls(aioclient_mock)


# --- NASA GIBS maps (Dark, Satellite) -----------------------------------------------

GIBS_RE = re.compile(r"^https://gibs\.earthdata\.nasa\.gov/wmts/epsg3857/best/")
# What GIBS answered for a Black Marble tile (2026-12): no-store, a stable ETag
BLACK_MARBLE_HEADERS = {
    "Cache-Control": "max-age=0, no-store, no-cache, must-revalidate",
    "Expires": "Thu, 1 Jan 1970 00:00:00 GMT",
    "ETag": "02hvk00gfaiib",
}


def _serve_gibs(aioclient_mock, *, status=200, headers=None) -> None:
    aioclient_mock.clear_requests()
    aioclient_mock.get(INDEX_URL, json=_index())
    aioclient_mock.get(TILE_RE, content=TILE)
    aioclient_mock.get(OSM_RE, content=OSM_TILE, headers=OSM_HEADERS)
    aioclient_mock.get(
        GIBS_RE,
        content=b"" if status == 304 else BASEMAP_TILE,
        status=status,
        headers=BLACK_MARBLE_HEADERS if headers is None else headers,
    )


def _gibs_calls(aioclient_mock) -> list[tuple[str, dict]]:
    return [
        (str(url), headers or {})
        for _, url, _, headers in aioclient_mock.mock_calls
        if GIBS_RE.match(str(url))
    ]


def test_every_map_the_widget_offers_is_served_and_credited():
    choices = next(o for o in RadarWidget.SCHEMA["options"] if o["key"] == "map_style")
    offered = {choice.lower() for choice in choices["options"]}
    assert offered == set(MAP_STYLES) == set(widget_radar.MAP_STYLES) == set(MAP_CREDITS)
    assert choices["default"].lower() == radar_source.DEFAULT_STYLE


def test_gibs_urls_put_the_row_before_the_column():
    """WMTS REST: {TileMatrix}/{TileRow}/{TileCol}, unlike OpenStreetMap's z/x/y."""
    for name, ext in (("dark", "png"), ("satellite", "jpeg")):
        assert MAP_STYLES[name].base_url.format(z=8, x=129, y=88).endswith(f"/8/88/129.{ext}")
    assert MAP_STYLES["streets"].base_url.format(z=8, x=129, y=88).endswith("/8/129/88.png")


def test_every_map_serves_the_deepest_basemap_zoom():
    """A GIBS tile matrix set ends at its level (zoom 9 of Level8 answers 400).

    The basemap is one zoom deeper than the radar, whose zoom is clamped
    to MAX_RADAR_ZOOM; every zoom the widget offers stays within that.
    """
    deepest = MAX_RADAR_ZOOM + 1
    assert max(widget_radar.ZOOMS.values()) + 1 <= deepest
    for style in MAP_STYLES.values():
        if match := re.search(r"GoogleMapsCompatible_Level(\d+)/", style.base_url):
            assert int(match.group(1)) >= deepest, style.base_url


async def test_a_zoom_past_the_radar_s_asks_gibs_for_level_8(hass, aioclient_mock, clock):
    _serve_gibs(aioclient_mock)
    snapshot = await get_radar_cache(hass).async_get(LAT, LON, 12, 7, style="dark", wait=5)
    assert snapshot is not None and snapshot.base is not None
    urls = [url for url, _ in _gibs_calls(aioclient_mock)]
    expected = {
        MAP_STYLES["dark"].base_url.format(z=8, x=x, y=y)
        for x, y, _, _ in basemap_cover(LAT, LON, 8, REGION_PX, REGION_PX)
    }
    assert set(urls) == expected
    assert len(urls) == len(expected)


@pytest.mark.parametrize("style", ["dark", "satellite"])
async def test_each_map_has_its_own_basemap_and_disk_folder(
    hass, aioclient_mock, clock, tile_dir, style
):
    _serve_gibs(aioclient_mock)
    streets = await _get(hass)
    other = await _get(hass, style=style)
    assert streets is not None and other is not None
    assert other is not streets
    assert other.base is not None and streets.base is not None
    assert other.base.tobytes() != streets.base.tobytes()
    assert other.frames == streets.frames  # the radar tiles are shared
    assert len(_calls(aioclient_mock, "tiles")) == 7
    folders = {path.relative_to(tile_dir).parts[0] for path in tile_dir.rglob("*.png")}
    assert folders == {"streets", style}


def _stitched(style: str, *colors: tuple[int, int, int]) -> list[tuple[int, ...]]:
    """One tile of vertical bands of ``colors``, stitched as ``style`` draws it."""
    tile = Image.new("RGBA", (256, 256))
    band = 256 // len(colors)
    for k, color in enumerate(colors):
        tile.paste((*color, 255), (k * band, 0, (k + 1) * band, 256))
    buf = BytesIO()
    tile.save(buf, format="PNG")
    image = radar_source._stitch([(0, 0, buf.getvalue())], MAP_STYLES[style])
    pixels = []
    for k in range(len(colors)):
        pixel = image.getpixel((k * band + band // 2, 10))
        assert isinstance(pixel, tuple)
        pixels.append(pixel)
    return pixels


def test_the_dark_map_lifts_its_land_off_the_sea():
    """Black Marble's sea and unlit land differ by a few levels; dimming alone loses it."""
    # Measured on real Black Marble tiles off Brest: sea, unlit land, a city
    sea, land, city = _stitched("dark", (4, 5, 15), (16, 18, 27), (255, 240, 200))
    assert land[0] - sea[0] >= 10
    # Half white at most (the Streets map peaks at 113 of 255): a backdrop
    assert city[0] <= 130
    # Grey: the lights' yellow would read as rain on the radar's ramp
    assert all(px[0] == px[1] == px[2] for px in (sea, land, city))
    linear = replace(MAP_STYLES["dark"], gamma=1.0)
    with patch.dict(MAP_STYLES, {"dark": linear}):
        flat_sea, flat_land, _ = _stitched("dark", (4, 5, 15), (16, 18, 27), (255, 240, 200))
    assert flat_land[0] - flat_sea[0] < 7


async def test_a_no_store_map_is_revalidated_hourly(hass, aioclient_mock, clock):
    """GIBS sends Black Marble with no-store but a stable ETag: a 304 keeps it."""
    _serve_gibs(aioclient_mock)
    snapshot = await _get(hass, style="dark")
    assert snapshot is not None and snapshot.base is not None
    count = len(_gibs_calls(aioclient_mock))

    clock.advance(map_tile_cache.MIN_LIFETIME - 60)
    _serve_gibs(aioclient_mock)
    assert await _get(hass, style="dark") is snapshot
    assert not _gibs_calls(aioclient_mock)

    clock.advance(120)
    _serve_gibs(aioclient_mock, status=304)
    assert await _get(hass, style="dark") is snapshot
    calls = _gibs_calls(aioclient_mock)
    assert len(calls) == count
    assert all(h["If-None-Match"] == BLACK_MARBLE_HEADERS["ETag"] for _, h in calls)


async def test_gibs_requests_name_the_integration(hass, aioclient_mock, clock):
    _serve_gibs(aioclient_mock)
    await _get(hass, style="satellite")
    calls = _gibs_calls(aioclient_mock)
    assert calls
    assert all(USER_AGENT_RE.match(headers["User-Agent"]) for _, headers in calls)
