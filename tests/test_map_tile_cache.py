"""``map_tile_cache``: map tiles on disk, as long as their caching headers allow."""

from __future__ import annotations

import ast
import os
import time
from pathlib import Path

import pytest

from custom_components.geekmagic import map_tile_cache
from custom_components.geekmagic.map_tile_cache import (
    DEFAULT_LIFETIME,
    MIN_LIFETIME,
    CachedTile,
    evict,
    freshness,
    read,
    write,
)

NOW = 1_800_000_000.0
URL = "https://tile.openstreetmap.org/8/133/86.png"
KEY = ("streets", 8, 133, 86)


def _tile(data: bytes = b"png", url: str = URL, **kwargs) -> CachedTile:
    fields = {
        "etag": '"abc"',
        "last_modified": "Tue, 01 Dec 2026 10:00:00 GMT",
        "fresh_until": NOW + 3600,
        "stale_until": NOW + 7200,
        **kwargs,
    }
    return CachedTile(url=url, data=data, **fields)


# --- freshness -------------------------------------------------------------------------


def test_max_age_less_age():
    # What tile.openstreetmap.org answers
    headers = {
        "Cache-Control": "max-age=90574, stale-while-revalidate=604800, stale-if-error=604800",
        "Age": "17061",
        "Expires": "Thu, 03 Dec 2026 19:48:17 GMT",
    }
    fresh, stale = freshness(headers, NOW)
    assert fresh == NOW + 90574 - 17061
    assert stale == fresh + 604800


def test_expires_relative_to_date():
    headers = {
        "Date": "Fri, 04 Dec 2026 00:00:00 GMT",
        "Expires": "Fri, 11 Dec 2026 00:00:00 GMT",
    }
    fresh, stale = freshness(headers, NOW)
    assert fresh == NOW + 7 * 24 * 3600
    # Without stale-if-error, as long again on errors
    assert stale == fresh + 7 * 24 * 3600


def test_no_caching_headers_keep_seven_days():
    assert freshness({}, NOW)[0] == NOW + DEFAULT_LIFETIME


@pytest.mark.parametrize(
    "headers",
    [
        {"Cache-Control": "no-cache"},
        {"Cache-Control": "max-age=0"},
        {"Cache-Control": "max-age=60", "Age": "600"},
        {"Expires": "0"},
    ],
)
def test_never_revalidated_more_than_hourly(headers):
    assert freshness(headers, NOW)[0] == NOW + MIN_LIFETIME


def test_must_revalidate_never_stands_in():
    fresh, stale = freshness({"Cache-Control": "max-age=86400, must-revalidate"}, NOW)
    assert fresh == stale == NOW + 86400


# --- disk ------------------------------------------------------------------------------


def test_round_trip(tmp_path):
    tile = _tile(b"\x89PNG-bytes")
    write(tmp_path, KEY, tile)
    assert read(tmp_path, KEY, URL) == tile
    assert (tmp_path / "streets" / "8" / "133" / "86.png").read_bytes() == b"\x89PNG-bytes"


def test_a_tile_of_another_url_is_a_miss(tmp_path):
    write(tmp_path, KEY, _tile())
    assert read(tmp_path, KEY, "https://tile.example/8/133/86.png") is None


@pytest.mark.parametrize("sidecar", ["", "{", "[]", f'{{"url": "{URL}"}}'])
def test_a_damaged_entry_is_a_miss(tmp_path, sidecar):
    write(tmp_path, KEY, _tile())
    (tmp_path / "streets" / "8" / "133" / "86.json").write_text(sidecar)
    assert read(tmp_path, KEY, URL) is None


def test_a_missing_entry_is_a_miss(tmp_path):
    assert read(tmp_path, KEY, URL) is None


def test_conditional_headers():
    assert _tile().conditional_headers() == {
        "If-None-Match": '"abc"',
        "If-Modified-Since": "Tue, 01 Dec 2026 10:00:00 GMT",
    }
    assert _tile(etag=None, last_modified=None).conditional_headers() == {}


def test_fresh_and_stale():
    tile = _tile()
    assert tile.is_fresh(NOW) and tile.usable_on_error(NOW)
    assert not tile.is_fresh(NOW + 3600) and tile.usable_on_error(NOW + 3600)
    assert not tile.usable_on_error(NOW + 7200)


def test_evicts_the_least_recently_used(tmp_path):
    keys = [("streets", 8, x, 86) for x in range(4)]
    for age, key in enumerate(keys):
        write(tmp_path, key, _tile(bytes(1000), url=f"u{key[2]}"))
        image = tmp_path / "streets" / "8" / str(key[2]) / "86.png"
        # Used a while ago, oldest first (reading marks a tile used now)
        stamp = time.time() - 1000 + age
        os.utime(image, (stamp, stamp))
    # Reading a tile makes it the most recently used
    assert read(tmp_path, keys[0], "u0") is not None
    sizes = sum(p.stat().st_size for p in tmp_path.rglob("*") if p.is_file())

    evict(tmp_path, max_bytes=sizes - 1)

    assert read(tmp_path, keys[1], "u1") is None
    assert read(tmp_path, keys[0], "u0") is not None
    assert read(tmp_path, keys[2], "u2") is not None
    evict(tmp_path, max_bytes=0)
    assert not list(tmp_path.rglob("*.png"))


def test_evict_without_a_cache_folder(tmp_path):
    evict(tmp_path / "missing")


def test_map_tile_cache_is_ha_free():
    source = Path(map_tile_cache.__file__).read_text()
    imported = {
        alias.name.split(".")[0]
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {
        (node.module or "").split(".")[0]
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ImportFrom)
    }
    assert "homeassistant" not in imported
    assert "aiohttp" not in imported


def test_evict_skips_a_tile_that_vanished_mid_pass(tmp_path, monkeypatch):
    """A tile removed between the glob and the stat is skipped, not fatal:
    one OSError used to abandon the whole eviction."""
    for x in range(3):
        write(tmp_path, ("streets", 8, x, 86), _tile(bytes(1000), url=f"u{x}"))

    real_stat = Path.stat

    def vanishing(self, **kwargs):
        if self.parent.name == "1":
            raise FileNotFoundError(self)
        return real_stat(self, **kwargs)

    monkeypatch.setattr(Path, "stat", vanishing)
    evict(tmp_path, max_bytes=0)

    # rglob, not exists(): the patch above makes stat() raise for this tile.
    assert [p.parent.name for p in tmp_path.rglob("*.png")] == ["1"]


def test_evict_continues_past_a_file_it_cannot_remove(tmp_path, monkeypatch):
    """Same, for the unlink: a locked tile must not stop the ones after it."""
    for x in range(3):
        write(tmp_path, ("streets", 8, x, 86), _tile(bytes(1000), url=f"u{x}"))

    real_unlink = Path.unlink

    def busy(self, missing_ok=False):
        if self.parent.name == "1":
            raise OSError("busy")
        return real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", busy)
    evict(tmp_path, max_bytes=0)

    assert sorted(p.parent.name for p in tmp_path.rglob("*.png")) == ["1"]
