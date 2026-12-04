"""``radar_tiles``: radar geometry, frame selection, per-cell images, next-hour parsing."""

from __future__ import annotations

import ast
import base64
import io
from pathlib import Path
from typing import cast

import pytest
from PIL import Image

from custom_components.geekmagic import radar_tiles
from custom_components.geekmagic.radar_tiles import (
    DRY,
    RAIN_HEAVY,
    RAIN_LIGHT,
    RAIN_MODERATE,
    REGION_PX,
    VIEW_SPAN,
    RadarSnapshot,
    basemap_cover,
    cell_source_size,
    colorize,
    decode_field,
    home_offset,
    mercator_px,
    parse_index,
    parse_next_hour,
    radar_tile_url,
    ramp_color,
    rounded_location,
    select_frames,
    stitch_basemap,
)

NEWEST = 1_736_937_000


def _png(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def _decode(uri: str) -> Image.Image:
    assert uri.startswith("data:image/png;base64,")
    image = Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1])))
    image.load()
    return image


# --- geometry ---------------------------------------------------------------------


def test_mercator_reference_points():
    assert mercator_px(0, 0, 0) == pytest.approx((128, 128))
    assert mercator_px(0, -180, 1) == pytest.approx((0, 256))
    # A 512 px tile at zoom z is the 256 px grid at z + 1
    assert mercator_px(50.0, 8.0, 7, 512) == pytest.approx(mercator_px(50.0, 8.0, 8))
    # Classic XYZ tile of (50, 8) at zoom 8: column 133, row 86
    x, y = mercator_px(50.0, 8.0, 8)
    assert (int(x // 256), int(y // 256)) == (133, 86)


def test_mercator_clamps_latitude():
    assert mercator_px(89.9, 0, 3) == mercator_px(radar_tiles.MAX_LATITUDE, 0, 3)
    assert mercator_px(-90, 0, 3)[1] == pytest.approx(256 * 8)
    assert mercator_px(90, 0, 3)[1] == pytest.approx(0, abs=1e-6)


def test_basemap_cover_tiles_the_box():
    tiles = basemap_cover(50.0, 8.0, 8, REGION_PX, REGION_PX)
    assert 4 <= len(tiles) <= 9
    canvas = Image.new("1", (REGION_PX, REGION_PX), 0)
    for _, _, left, top in tiles:
        canvas.paste(1, (left, top, left + 256, top + 256))
    assert canvas.getextrema() == (1, 1)
    assert all(-256 < left <= 0 or 0 <= left < REGION_PX for _, _, left, _ in tiles)
    assert {(x, y) for x, y, _, _ in tiles} >= {(133, 86)}


def test_basemap_cover_wraps_the_antimeridian_and_skips_beyond_the_poles():
    tiles = basemap_cover(85.0, -180.0, 6, REGION_PX, REGION_PX)
    assert {x for x, _, _, _ in tiles} == {63, 0}
    assert all(y >= 0 for _, y, _, _ in tiles)


def test_rounded_location_never_negative_zero():
    assert rounded_location(-0.04, -0.01) == (0.0, 0.0)
    assert str(rounded_location(-0.04, -0.01)[0]) == "0.0"
    assert rounded_location(50.04, 8.06) == (50.0, 8.1)
    assert rounded_location(10, 190) == (10.0, -170.0)


def test_tile_url_carries_rounded_coordinates_and_clamped_zoom():
    url = radar_tile_url("https://tiles.example", "/v2/radar/abc", 50.04, 7.96, 9)
    assert url == "https://tiles.example/v2/radar/abc/512/7/50.0/8.0/2/1_1.png"
    grey = radar_tile_url(
        "https://tiles.example", "/v2/radar/1", 50.04, 7.96, 7, scheme=0, options="0_0"
    )
    assert grey == "https://tiles.example/v2/radar/1/512/7/50.0/8.0/0/0_0.png"


def test_home_offset_signs():
    # Home east of the rounded point: positive x; north of it: negative y
    dx, dy = home_offset(50.04, 8.04, 7)
    assert dx > 0
    assert dy < 0
    dx, dy = home_offset(49.96, 7.96, 7)
    assert dx < 0
    assert dy > 0
    assert home_offset(50.0, 8.0, 7) == pytest.approx((0, 0))
    # 0.04° of longitude at zoom 7 is 0.04 / 360 * 65536 px
    assert home_offset(50.0, 8.04, 7)[0] == pytest.approx(0.04 / 360 * 65536, rel=1e-3)


# --- the index ------------------------------------------------------------------------


def _index(times: list[int]) -> dict:
    return {
        "host": "https://tilecache.example",
        "radar": {"past": [{"time": t, "path": f"/v2/radar/{t}"} for t in times]},
    }


def test_parse_index_sorts_and_skips_garbage():
    data = _index([NEWEST, NEWEST - 600])
    data["radar"]["past"] += [
        {"time": "x", "path": "/a"},
        {"time": 1, "path": "relative"},
        {"time": True, "path": "/b"},
        "garbage",
    ]
    host, frames = parse_index(data) or ("", [])
    assert host == "https://tilecache.example"
    assert frames == [(NEWEST - 600, f"/v2/radar/{NEWEST - 600}"), (NEWEST, f"/v2/radar/{NEWEST}")]


@pytest.mark.parametrize(
    "data",
    [None, [], {}, {"host": "http://insecure", "radar": {"past": []}}, {"host": "https://x"}],
)
def test_parse_index_rejects_unusable_bodies(data):
    assert parse_index(data) is None


def test_select_frames_takes_every_frame_by_default():
    frames = [(NEWEST - 600 * i, f"/p{i}") for i in range(13)][::-1]
    assert [t for t, _ in select_frames(frames, 13)] == [t for t, _ in frames]
    assert [t for t, _ in select_frames(frames, 3)] == [NEWEST - 1200, NEWEST - 600, NEWEST]


def test_select_frames_newest_then_every_second_back():
    frames = [(NEWEST - 600 * i, f"/p{i}") for i in range(13)][::-1]
    picked = select_frames(frames, 7, step=1200)
    assert [t for t, _ in picked] == [NEWEST - 1200 * k for k in range(6, -1, -1)]
    assert [t for t, _ in select_frames(frames, 4, step=1200)] == [
        NEWEST - 1200 * k for k in (3, 2, 1, 0)
    ]
    # A missing frame leaves a gap
    gappy = [f for f in frames if f[0] != NEWEST - 2400]
    assert NEWEST - 2400 not in [t for t, _ in select_frames(gappy, 7, step=1200)]
    assert select_frames([], 7) == []


# --- images --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rgba", "expected"),
    [
        ((0, 0, 0, 0), 0),
        ((99, 97, 89, 20), 0),  # too faint to show
        ((222, 208, 151, 190), 9),  # translucent drizzle
        ((136, 221, 238, 255), 10),
        ((0, 163, 224, 255), 15),
        ((0, 71, 104, 255), 29),
        ((255, 238, 0, 255), 30),
        ((255, 129, 0, 255), 39),
        ((242, 54, 0, 255), 45),
        ((255, 0, 255, 255), 56),
        ((1, 162, 223, 255), 15),  # off-palette: the nearest step
    ],
)
def test_universal_blue_decodes_to_dbz(rgba, expected):
    tile = Image.new("RGBA", (1, 1), rgba)
    assert decode_field(tile, radar_tiles.SCHEME_UNIVERSAL_BLUE).getpixel((0, 0)) == expected


def test_universal_blue_decodes_each_pixel_in_place():
    """Every pixel of a tile decodes to its own colour's dBZ, at its own position."""
    colors = [(136, 221, 238, 255), (255, 238, 0, 255), (0, 0, 0, 0), (242, 54, 0, 255)]
    tile = Image.new("RGBA", (3, 2))
    for i, xy in enumerate((x, y) for y in range(2) for x in range(3)):
        tile.putpixel(xy, colors[i % len(colors)])
    field = decode_field(tile, radar_tiles.SCHEME_UNIVERSAL_BLUE)
    assert field.mode == "L"
    assert field.size == tile.size
    for y in range(2):
        for x in range(3):
            pixel = cast("tuple[int, int, int, int]", tile.getpixel((x, y)))
            assert field.getpixel((x, y)) == radar_tiles._universal_blue_dbz(pixel), (x, y)


def test_grey_decodes_to_dbz_and_fades_edges():
    tile = Image.new("RGBA", (4, 1))
    # grey = dBZ + 32; alpha 0 is no echo; a faint edge pixel fades
    tile.putdata([(0, 0, 0, 0), (62, 62, 62, 255), (34, 34, 34, 255), (62, 62, 62, 85)])
    field = decode_field(tile, radar_tiles.SCHEME_GREY)
    assert field.mode == "L"
    assert list(field.tobytes()) == [0, 30, 0, 15]


def test_grey_snow_flag_is_not_intensity():
    # Snow sets the high bit: 128 is a snowy area with no echo, 172 is
    # snow at 12 dBZ (not 140 dBZ of hail)
    tile = Image.new("RGBA", (3, 1))
    tile.putdata([(128, 128, 128, 255), (172, 172, 172, 255), (44, 44, 44, 255)])
    field = decode_field(tile, radar_tiles.SCHEME_GREY)
    assert list(field.tobytes()) == [0, 12, 12]


def test_colorize_uses_the_ramp_with_alpha():
    field = Image.new("L", (4, 1))
    field.putdata([0, 12, 29, 40])
    image = colorize(field)
    assert image.mode == "P"
    raw = image.convert("RGBA").tobytes()
    px = [tuple(raw[i : i + 4]) for i in range(0, len(raw), 4)]
    assert px[0][3] == 0
    assert 0 < px[1][3] < 255  # light rain lets the map through
    assert px[2][2] > px[2][0]  # blue
    assert px[3][:3] == ramp_color(41)[:3]  # heavy: warm, opaque
    assert px[3][3] == 255


def test_ramp_steps_hard_into_heavy_rain():
    # No grey blend between the blues and the yellow
    below, above = ramp_color(29.5), ramp_color(30.5)
    assert below[2] > 200
    assert above[0] == 255
    assert above[2] < 10


def _png_grey(width: int, height: int, dots: list[tuple[int, int, int, int]]) -> bytes:
    """A greyscale-scheme tile: rectangles (x, y, size, dBZ) on no echo."""
    tile = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for x, y, size, dbz in dots:
        v = dbz + radar_tiles.GREY_DBZ_OFFSET
        tile.paste((v, v, v, 255), (x, y, x + size, y + size))
    return _png(tile)


@pytest.mark.skipif(not radar_tiles.radar_motion.AVAILABLE, reason="numpy")
def test_in_between_moments_move_the_rain():
    # A block of rain moves 20 px east between two frames: half-way, it
    # is half-way (not two faded copies).
    a = _png_grey(512, 512, [(200, 236, 40, 25)])
    b = _png_grey(512, 512, [(220, 236, 40, 25)])
    snapshot = RadarSnapshot(
        [(NEWEST - 600, a), (NEWEST, b)], (0, 0), scheme=radar_tiles.SCHEME_GREY
    )
    middle = snapshot.field_at(NEWEST - 300)
    assert middle is not None
    size = radar_tiles.FIELD_PX
    row = middle.tobytes()[size * (size // 2) : size * (size // 2 + 1)]
    wet = [x for x, v in enumerate(row) if v >= 20]
    # The block spans 40 px; in the field it starts at 200 - (256 - size / 2)
    # (a) and 20 px further (b): half-way, 10 px further than a
    start = 200 - (256 - size // 2)
    assert abs(wet[0] - (start + 10)) <= 2
    assert abs(len(wet) - 40) <= 3
    assert snapshot.field_at(NEWEST - 600) is snapshot.fields()[0][1]
    assert snapshot.field_at(NEWEST + 999) is snapshot.fields()[-1][1]


def test_fields_keep_a_margin_around_the_view():
    # Rain just outside the view is decoded too, so in-between moments
    # move it in instead of repeating the field's border
    tile = _png_grey(512, 512, [(256 - VIEW_SPAN // 2 - 20, 250, 10, 25)])
    snapshot = RadarSnapshot([(NEWEST, tile)], (0, 0), scheme=radar_tiles.SCHEME_GREY)
    field = snapshot.fields()[0][1]
    assert field.size == (radar_tiles.FIELD_PX, radar_tiles.FIELD_PX)
    assert radar_tiles.FIELD_PX - VIEW_SPAN >= 60
    assert field.getbbox() is not None  # the outside rain is there


def test_without_numpy_the_nearest_frame_shows(monkeypatch):
    monkeypatch.setattr(radar_tiles.radar_motion, "AVAILABLE", False)
    a = _png_grey(512, 512, [(200, 236, 40, 25)])
    b = _png_grey(512, 512, [(220, 236, 40, 25)])
    snapshot = RadarSnapshot(
        [(NEWEST - 600, a), (NEWEST, b)], (0, 0), scheme=radar_tiles.SCHEME_GREY
    )
    fields = snapshot.fields()
    assert snapshot.field_at(NEWEST - 400) is fields[0][1]
    assert snapshot.field_at(NEWEST - 200) is fields[1][1]


def test_cells_draw_the_moments_asked_for():
    a = _png_grey(512, 512, [(200, 236, 40, 25)])
    b = _png_grey(512, 512, [(220, 236, 40, 25)])
    snapshot = RadarSnapshot(
        [(NEWEST - 600, a), (NEWEST, b)], (0, 0), scheme=radar_tiles.SCHEME_GREY
    )
    times = (NEWEST - 600, NEWEST - 300, NEWEST)
    cell = snapshot.for_cell(240, 240, times)
    assert [t for t, _ in cell.frames] == list(times)
    assert snapshot.for_cell(240, 240, times) is cell
    assert [t for t, _ in snapshot.for_cell(240, 240).frames] == [NEWEST - 600, NEWEST]


def _tile_with_dot(dx: int, dy: int) -> bytes:
    """A 512 Universal Blue tile with one heavy-rain pixel at (256 + dx, 256 + dy)."""
    tile = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    tile.putpixel((256 + dx, 256 + dy), (255, 210, 0, 255))
    return _png(tile)


@pytest.mark.parametrize(("width", "height"), [(240, 240), (228, 150), (72, 72), (111, 72)])
def test_cells_are_cropped_around_home(width, height):
    # Home sits 10 px east and 6 px north of the tile centre: the echo
    # drawn exactly at home lands at the middle of every crop.
    snapshot = RadarSnapshot([(NEWEST, _tile_with_dot(10, -6))], (10.0, -6.0))
    cell = snapshot.for_cell(width, height)
    src_w, src_h = cell_source_size(width, height)
    assert cell.src_size == (src_w, src_h)
    assert max(src_w, src_h) == VIEW_SPAN
    frame = _decode(cell.frames[0][1])
    assert frame.size == (src_w, src_h)
    hot = [(x, y) for y in range(src_h) for x in range(src_w) if frame.getpixel((x, y)) != 0]
    assert len(hot) == 1
    x, y = hot[0]
    assert abs(x - src_w / 2) <= 1
    assert abs(y - src_h / 2) <= 1
    assert cell.base_uri is None


def test_cell_sizes():
    assert cell_source_size(240, 240) == (267, 267)
    assert cell_source_size(228, 150) == (267, 176)
    assert cell_source_size(72, 72) == (267, 267)


def test_the_basemap_is_cropped_too():
    base = Image.new("RGBA", (REGION_PX, REGION_PX), (40, 40, 40, 255))
    snapshot = RadarSnapshot([(NEWEST, _tile_with_dot(0, 0))], (0, 0), base)
    cell = snapshot.for_cell(228, 150)
    assert cell.base_uri is not None
    assert _decode(cell.base_uri).size == (267, 176)


def test_for_cell_is_memoized_per_size():
    snapshot = RadarSnapshot([(NEWEST, _tile_with_dot(0, 0))], (0, 0))
    first = snapshot.for_cell(240, 240)
    assert snapshot.for_cell(240, 240) is first
    assert snapshot.for_cell(120, 120) is not first


def test_for_cell_keeps_the_most_recently_used_crops():
    snapshot = RadarSnapshot([(NEWEST, _tile_with_dot(0, 0))], (0, 0))
    first = snapshot.for_cell(240, 240)
    for size in range(100, 100 + radar_tiles.MAX_CELLS - 1):
        snapshot.for_cell(size, size)
    # Asked for again, the oldest crop is the most recently used one
    assert snapshot.for_cell(240, 240) is first
    snapshot.for_cell(50, 50)
    assert snapshot.for_cell(240, 240) is first
    # The least recently used one went
    assert len(snapshot._cells) == radar_tiles.MAX_CELLS
    assert (100, 100, None) not in snapshot._cells


def test_corrupt_frame_costs_only_itself():
    snapshot = RadarSnapshot(
        [(NEWEST - 1200, b"not a png"), (NEWEST, _tile_with_dot(0, 0))], (0, 0)
    )
    cell = snapshot.for_cell(120, 120)
    assert [t for t, _ in cell.frames] == [NEWEST]


def test_stitch_basemap_places_tiles():
    red = _png(Image.new("RGB", (256, 256), (200, 0, 0)))
    blue = _png(Image.new("RGB", (256, 256), (0, 0, 200)))
    canvas = stitch_basemap([(-100, -100, red), (156, -100, blue)], 200, 200)
    assert canvas.getpixel((10, 10)) == (200, 0, 0, 255)
    assert canvas.getpixel((190, 10)) == (0, 0, 200, 255)
    assert canvas.getpixel((10, 190)) == (0, 0, 0, 0)


def test_radar_tiles_is_ha_free():
    source = Path(radar_tiles.__file__).read_text(encoding="utf-8")
    modules = {
        node.module or ""
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ImportFrom)
    } | {
        alias.name
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    assert not any(m.startswith(("homeassistant", "aiohttp")) for m in modules)


# --- next-hour forecast ---------------------------------------------------------------


def test_meteo_france_phrases():
    forecast = {
        "0 min": "Temps sec",
        "5 min": "Temps sec",
        "10 min": "Pluie faible",
        "15 min": "Pluie modérée",
        "20 min": "Pluie forte",
        "25 min": "Pluie forte",
        "35 min": "Pluie faible",
        "45 min": "Temps sec",
        "55 min": "Neige",
    }
    assert parse_next_hour(forecast) == [
        (0, 5, DRY),
        (5, 10, DRY),
        (10, 15, RAIN_LIGHT),
        (15, 20, RAIN_MODERATE),
        (20, 25, RAIN_HEAVY),
        (25, 35, RAIN_HEAVY),
        (35, 45, RAIN_LIGHT),
        (45, 55, DRY),
        (55, 60, None),
    ]


def test_numeric_dict_and_list():
    assert parse_next_hour({"0": 0, "30": 1.2, "45": "8"}) == [
        (0, 30, DRY),
        (30, 45, RAIN_LIGHT),
        (45, 60, RAIN_HEAVY),
    ]
    assert parse_next_hour([0, 3.0, 0.5, 10]) == [
        (0, 15, DRY),
        (15, 30, RAIN_MODERATE),
        (30, 45, RAIN_LIGHT),
        (45, 60, RAIN_HEAVY),
    ]


def test_json_string_and_unplaceable_keys():
    assert parse_next_hour('{"0 min": "Pluie faible"}') == [(0, 60, RAIN_LIGHT)]
    # Keys that aren't minutes keep their order, spread over the hour
    assert parse_next_hour({"soon": 0, "later": 5}) == [(0, 30, DRY), (30, 60, RAIN_MODERATE)]


@pytest.mark.parametrize(
    "value",
    [None, "", "Temps sec", 42, [], {}, object(), b"bytes", {"90 min": 1}],
)
def test_garbage_forecasts_yield_no_segments(value):
    assert parse_next_hour(value) == []


def test_unknown_values_are_muted_not_dropped():
    assert parse_next_hour([None, True, "?", -1]) == [
        (0, 15, None),
        (15, 30, None),
        (30, 45, None),
        (45, 60, None),
    ]
