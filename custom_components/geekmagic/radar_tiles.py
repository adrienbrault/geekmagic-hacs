"""Rain radar geometry, frame selection and per-cell images (HA-free).

The Rain Radar widget shows radar frames (LibreWXR or RainViewer) over a
basemap (Esri or OpenStreetMap).
``radar_source`` fetches the bytes in Home Assistant; everything that
works on them lives here, so tools and tests run it without Home
Assistant (no ``homeassistant`` or ``aiohttp`` import):

- web-mercator geometry: ``mercator_px``, ``basemap_cover``, ``home_offset``
- which frames of the radar index to show: ``parse_index``,
  ``select_frames``
- intensity: ``decode_field`` turns either source's tiles into one dBZ
  field, ``colorize`` draws it with the widget's colour ramp
- ``RadarSnapshot``: the fetched frames and basemap of one location,
  turned into ``RadarCell`` images cropped to one cell size, with
  in-between moments interpolated along the rain's motion
  (``radar_motion``)
- ``parse_next_hour``: a next-hour precipitation forecast attribute,
  whatever its shape, as timeline segments

Geometry: a RainViewer 512-px tile at zoom ``z`` is centred exactly on
the requested lat/lon and spans 512 px of a ``512 * 2**z`` px world, i.e.
the same pixel grid as 256-px XYZ tiles at ``z + 1`` (the basemap zoom).
"""

from __future__ import annotations

import base64
import bisect
import io
import itertools
import json
import logging
import math
import re
import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

from PIL import Image, ImageChops

from . import radar_motion

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

_LOGGER = logging.getLogger(__name__)

MAX_LATITUDE = 85.05112878
RADAR_TILE_PX = 512
BASEMAP_TILE_PX = 256
# RainViewer serves zoom 0-7 (z8+ answers HTTP 200 with a "Zoom Level Not
# Supported" picture), so every requested zoom is clamped to this range.
MIN_RADAR_ZOOM = 1
MAX_RADAR_ZOOM = 7
# Source pixels shown across a cell's long side (0.9 CSS px per tile px in
# a 240 px cell, the scale the widget was designed at).
VIEW_SPAN = 267
# Square of source pixels kept around home: VIEW_SPAN plus rounding slack.
REGION_PX = 272
# Square of radar decoded around home: REGION_PX plus a margin, so rain
# moving in from outside the view is there to interpolate (no smearing
# of the border in the in-between moments)
FIELD_PX = REGION_PX + 80
# Frames in the radar index are 600 s apart; every one is fetched (the
# smooth animation draws the minutes in between, the stepped one shows
# every second frame).
FRAME_STEP_SECONDS = 600
# Requested coordinates are rounded to this many decimals (0.1°): the
# exact home location never leaves Home Assistant, and nearby homes share
# the servers' cache.
COORD_DECIMALS = 1

# How a source's tiles encode intensity: "grey" is LibreWXR's black and
# white scheme (grey level = dBZ + 32, alpha 0 where there is no echo);
# "universal_blue" is RainViewer's colour ramp, decoded back to dBZ.
SCHEME_GREY = "grey"
SCHEME_UNIVERSAL_BLUE = "universal_blue"
SCHEME_IDS: dict[str, int] = {SCHEME_GREY: 0, SCHEME_UNIVERSAL_BLUE: 2}
# Tile options per scheme, "<smooth>_<snow>". Greyscale tiles come without
# snow flags: smoothing blends a flagged snowy area (level 128) with empty
# pixels into nonsense intensities at its edges.
TILE_OPTIONS: dict[str, str] = {SCHEME_GREY: "1_0", SCHEME_UNIVERSAL_BLUE: "1_1"}
GREY_DBZ_OFFSET = 32
# Grey levels with this bit set are snow (the level is in the low 7 bits)
SNOW_FLAG = 128
# Fields hold dBZ as 0-255 (0 = no echo); echoes weaker than this are dropped
MIN_DBZ = 4

# Universal Blue: one colour per dB. Translucent tans below 10 dBZ, then
# blues (10-29), yellow to orange (30-39), reds, magenta and white.
_UB_BLUES = (
    (136, 221, 238), (108, 209, 235), (81, 197, 232), (54, 186, 229), (27, 174, 226),
    (0, 163, 224), (0, 154, 213), (0, 145, 202), (0, 136, 191), (0, 127, 180),
    (0, 119, 170), (0, 112, 163), (0, 105, 156), (0, 98, 149), (0, 91, 142),
    (0, 85, 136), (0, 81, 128), (0, 78, 120), (0, 74, 112), (0, 71, 104),
)  # fmt: skip
_UB_WARM = (
    (255, 238, 0), (255, 224, 0), (255, 210, 0), (255, 197, 0), (255, 183, 0),
    (255, 170, 0), (255, 159, 0), (255, 149, 0), (255, 139, 0), (255, 129, 0),
)  # fmt: skip
UNIVERSAL_BLUE: tuple[tuple[int, tuple[int, int, int]], ...] = (
    *((10 + i, c) for i, c in enumerate(_UB_BLUES)),
    *((30 + i, c) for i, c in enumerate(_UB_WARM)),
    (42, (255, 100, 0)), (44, (255, 68, 0)), (45, (242, 54, 0)), (48, (200, 0, 0)),
    (52, (160, 0, 40)), (56, (255, 0, 255)), (62, (255, 255, 255)),
)  # fmt: skip

# Colour ramp of the drawn radar: (dBZ, RGBA), linear in between. Weak
# echoes are translucent so the map shows through; heavy rain is opaque.
RAMP: tuple[tuple[float, tuple[int, int, int, int]], ...] = (
    (MIN_DBZ, (110, 190, 255, 0)),
    (12, (110, 190, 255, 140)),
    (20, (50, 140, 255, 210)),
    (29.9, (30, 85, 225, 240)),
    # A hard step into heavy rain: a blend of blue and yellow reads as grey
    (30, (255, 220, 0, 255)),
    (40, (255, 130, 0, 255)),
    (48, (240, 40, 60, 255)),
    (56, (230, 60, 230, 255)),
)
# The drawn ramp steps every this many dB: a few dozen palette entries keep
# the GIF small and its colours stable from frame to frame
RAMP_STEP = 2
# Cell crops one snapshot keeps (``RadarSnapshot.for_cell``), least
# recently used dropped first: every display's size and options (a smooth
# cell and its stepped fallback each), plus the editor's previews
MAX_CELLS = 16


# --- geometry ----------------------------------------------------------------


def mercator_px(
    lat: float, lon: float, zoom: int, tile_px: int = BASEMAP_TILE_PX
) -> tuple[float, float]:
    """World pixel of ``lat``/``lon`` in a ``tile_px * 2**zoom`` px web-mercator world.

    Latitude is clamped to the projection's +-85.05°; longitude is taken
    as given (callers wrap tile columns).
    """
    world = tile_px * (2**zoom)
    lat = max(-MAX_LATITUDE, min(MAX_LATITUDE, lat))
    sin = math.sin(math.radians(lat))
    x = (lon + 180.0) / 360.0 * world
    y = (0.5 - math.log((1 + sin) / (1 - sin)) / (4 * math.pi)) * world
    return x, y


def basemap_cover(
    lat: float, lon: float, zoom: int, width: int, height: int
) -> list[tuple[int, int, int, int]]:
    """The 256-px tiles at ``zoom`` covering a ``width`` x ``height`` box centred on lat/lon.

    Returns ``(x, y, left, top)`` per tile: its XYZ column (wrapped around
    the antimeridian) and row, and where its top-left corner lands in the
    box. Rows beyond the poles are left out (the box stays transparent
    there).
    """
    cx, cy = mercator_px(lat, lon, zoom)
    origin_x = math.floor(cx - width / 2)
    origin_y = math.floor(cy - height / 2)
    count = 2**zoom
    rows = range(origin_y // BASEMAP_TILE_PX, (origin_y + height - 1) // BASEMAP_TILE_PX + 1)
    cols = range(origin_x // BASEMAP_TILE_PX, (origin_x + width - 1) // BASEMAP_TILE_PX + 1)
    return [
        (tx % count, ty, tx * BASEMAP_TILE_PX - origin_x, ty * BASEMAP_TILE_PX - origin_y)
        for ty in rows
        if 0 <= ty < count
        for tx in cols
    ]


def rounded_location(lat: float, lon: float) -> tuple[float, float]:
    """The coordinates RainViewer is asked for: rounded to 0.1°, never -0.0."""
    lat = max(-MAX_LATITUDE, min(MAX_LATITUDE, lat))
    lon = ((lon + 180.0) % 360.0) - 180.0
    return round(lat, COORD_DECIMALS) + 0.0, round(lon, COORD_DECIMALS) + 0.0


def clamp_zoom(zoom: int) -> int:
    """A RainViewer zoom the tile server actually renders."""
    return max(MIN_RADAR_ZOOM, min(MAX_RADAR_ZOOM, int(zoom)))


def home_offset(lat: float, lon: float, zoom: int) -> tuple[float, float]:
    """Where home sits relative to the centre of its (rounded) radar tile, in tile px.

    Positive x is east, positive y is south (screen axes).
    """
    rlat, rlon = rounded_location(lat, lon)
    hx, hy = mercator_px(lat, lon, zoom, RADAR_TILE_PX)
    cx, cy = mercator_px(rlat, rlon, zoom, RADAR_TILE_PX)
    world = RADAR_TILE_PX * (2**zoom)
    dx = (hx - cx + world / 2) % world - world / 2  # across the antimeridian
    return dx, hy - cy


def radar_tile_url(
    host: str,
    path: str,
    lat: float,
    lon: float,
    zoom: int,
    *,
    scheme: int = 2,
    options: str = "1_1",
) -> str:
    """URL of the 512-px radar tile of one frame, centred on the rounded location.

    ``scheme``: the colour scheme id (``SCHEME_IDS``); ``options``:
    ``<smooth>_<snow>`` (``TILE_OPTIONS``).
    """
    rlat, rlon = rounded_location(lat, lon)
    return (
        f"{host}{path}/{RADAR_TILE_PX}/{clamp_zoom(zoom)}/{rlat:.1f}/{rlon:.1f}"
        f"/{scheme}/{options}.png"
    )


# --- the RainViewer index ------------------------------------------------------


def parse_index(data: Any) -> tuple[str, list[tuple[int, str]]] | None:
    """``(host, [(time, path), ...])`` of a weather-maps.json body, oldest first.

    None when the body isn't usable. Malformed frames are skipped.
    """
    if not isinstance(data, dict):
        return None
    host = data.get("host")
    radar = data.get("radar")
    if not isinstance(host, str) or not host.startswith("https://") or not isinstance(radar, dict):
        return None
    past = radar.get("past")
    if not isinstance(past, list):
        return None
    frames: dict[int, str] = {}
    for frame in past:
        if not isinstance(frame, dict):
            continue
        stamp, path = frame.get("time"), frame.get("path")
        if (
            isinstance(stamp, int)
            and not isinstance(stamp, bool)
            and isinstance(path, str)
            and path.startswith("/")
            and ".." not in path
        ):
            frames[stamp] = path
    if not frames:
        return None
    return host.rstrip("/"), sorted(frames.items())


def select_frames(
    frames: Sequence[tuple[int, str]], count: int, step: int = FRAME_STEP_SECONDS
) -> list[tuple[int, str]]:
    """The newest frame and up to ``count - 1`` older ones ``step`` seconds apart, oldest first.

    A frame missing from the index (an outage) leaves a gap rather than
    pulling in a frame at the wrong time.
    """
    if not frames or count < 1:
        return []
    by_time = dict(frames)
    newest = max(by_time)
    picked = []
    for k in range(count):
        target = newest - k * step
        if target in by_time:
            picked.append((target, by_time[target]))
    return sorted(picked)


# --- images --------------------------------------------------------------------


def _nearest_dbz(rgb: tuple[int, int, int]) -> int:
    """The Universal Blue step closest to an opaque colour."""
    return min(
        UNIVERSAL_BLUE,
        key=lambda entry: sum((a - b) ** 2 for a, b in zip(entry[1], rgb, strict=True)),
    )[0]


def _universal_blue_dbz(rgba: tuple[int, ...]) -> int:
    """dBZ of one Universal Blue pixel (0: no echo)."""
    r, g, b = rgba[:3]
    a = rgba[3] if len(rgba) > 3 else 255
    if a == 255:
        return _nearest_dbz((r, g, b))
    # Translucent tans (drizzle, flurries): alpha 190 at 9 dBZ, 10 per dB
    dbz = round(9 - (190 - a) / 10)
    return dbz if a >= 60 and dbz >= MIN_DBZ else 0


def decode_field(tile: Image.Image, scheme: str) -> Image.Image:
    """A radar tile as an "L" image of dBZ (0 where there is no echo)."""
    rgba = tile.convert("RGBA")
    if scheme == SCHEME_GREY:
        # The high bit flags snow (128 alone: a snowy area without echo)
        dbz = rgba.getchannel("R").point(
            lambda v: (
                (v & (SNOW_FLAG - 1)) - GREY_DBZ_OFFSET
                if (v & (SNOW_FLAG - 1)) - GREY_DBZ_OFFSET >= MIN_DBZ
                else 0
            )
        )
        # Anti-aliased edges fade the echo out instead of ringing it
        alpha = rgba.getchannel("A").point(lambda v: min(255, round(v * 1.5)))
        return ImageChops.multiply(dbz, alpha)
    colors = rgba.getcolors(maxcolors=rgba.width * rgba.height) or []
    lut = {color: _universal_blue_dbz(color) for _, color in colors if isinstance(color, tuple)}
    pixels = cast("Iterable[tuple[int, ...]]", rgba.getdata())
    return Image.frombytes("L", rgba.size, bytes(map(lut.__getitem__, pixels)))


def ramp_color(dbz: float) -> tuple[int, int, int, int]:
    """The drawn RGBA of an echo of ``dbz`` (fully transparent below the ramp)."""
    if dbz < RAMP[0][0]:
        return (0, 0, 0, 0)
    for (low, c0), (high, c1) in itertools.pairwise(RAMP):
        if dbz <= high:
            f = (dbz - low) / (high - low)
            r, g, b, a = (round(x + (y - x) * f) for x, y in zip(c0, c1, strict=True))
            return (r, g, b, a)
    return RAMP[-1][1]


_LEVELS = 256 // RAMP_STEP
_LEVEL_COLORS = [ramp_color(level * RAMP_STEP + RAMP_STEP / 2) for level in range(_LEVELS)]
_LEVEL_COLORS[0] = (0, 0, 0, 0)
_RAMP_PALETTE = [channel for color in _LEVEL_COLORS for channel in color[:3]]
_RAMP_ALPHA = bytes(color[3] for color in _LEVEL_COLORS)


def colorize(field: Image.Image) -> Image.Image:
    """A dBZ field drawn with the ramp: a palette image with per-entry alpha."""
    levels = field.point(lambda v: v // RAMP_STEP if v >= MIN_DBZ else 0)
    image = Image.frombytes("P", field.size, levels.tobytes())
    image.putpalette(_RAMP_PALETTE)
    image.info["transparency"] = _RAMP_ALPHA
    return image


def _home_region(data: bytes, offset: tuple[float, float]) -> Image.Image:
    """The ``FIELD_PX`` square around home of one radar tile (blocking)."""
    with Image.open(io.BytesIO(data)) as tile:
        if tile.width > 2 * RADAR_TILE_PX or tile.height > 2 * RADAR_TILE_PX:
            msg = f"unexpected tile size {tile.size}"
            raise ValueError(msg)
        tile.load()
        cx = tile.width / 2 + offset[0]
        cy = tile.height / 2 + offset[1]
        return _crop_centered(tile.convert("RGBA"), cx, cy, FIELD_PX, FIELD_PX)


def _png_uri(image: Image.Image) -> str:
    buf = io.BytesIO()
    if image.mode == "P":
        image.save(buf, format="PNG", transparency=image.info.get("transparency", 0))
    else:
        image.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _crop_centered(
    image: Image.Image, cx: float, cy: float, width: int, height: int
) -> Image.Image:
    left = round(cx - width / 2)
    top = round(cy - height / 2)
    return image.crop((left, top, left + width, top + height))


def cell_source_size(width: int, height: int) -> tuple[int, int]:
    """Source pixels a ``width`` x ``height`` cell shows: VIEW_SPAN across its long side."""
    scale = max(width, height, 1) / VIEW_SPAN
    return max(1, round(width / scale)), max(1, round(height / scale))


@dataclass(frozen=True)
class RadarCell:
    """One snapshot cropped to one cell size, ready for the widget's HTML.

    ``frames`` are ``(epoch seconds, data URI)`` in the order asked for
    (oldest first by default); every image (frames, ``base_uri``,
    ``labels_uri``) is ``src_size`` source pixels with home at its centre.
    ``smooth``: the frames are a smooth animation's moments (one tick
    each). ``fallback``: the same cell in stepped frames, for when the
    smooth loop's GIF is over the upload budget (``view.render_animated``).
    """

    frames: tuple[tuple[int, str], ...]
    base_uri: str | None
    labels_uri: str | None
    src_size: tuple[int, int]
    smooth: bool = False
    fallback: RadarCell | None = None


class RadarSnapshot:
    """The radar frames and basemap of one location, as fetched.

    Immutable once built; ``radar_source`` hands out the same instance
    while nothing changes, so the decoded fields, the motion between
    frames and the per-size crops below are computed once per new frame,
    not per render. Safe to share between executor threads.
    """

    def __init__(
        self,
        frames: Sequence[tuple[int, bytes]],
        offset: tuple[float, float],
        base: Image.Image | None = None,
        labels: Image.Image | None = None,
        scheme: str = SCHEME_UNIVERSAL_BLUE,
    ) -> None:
        """``frames``: (time, radar tile PNG) oldest first.

        ``offset``: home relative to the tiles' centre (``home_offset``).
        ``base`` / ``labels``: basemap layers, ``REGION_PX`` square and
        centred on home (``basemap_cover``), or None when not loaded.
        ``scheme``: how the tiles encode intensity (``SCHEME_IDS``).
        """
        self.frames: tuple[tuple[int, bytes], ...] = tuple(sorted(frames))
        self.offset = offset
        self.base = base
        self.labels = labels
        self.scheme = scheme
        self._lock = threading.RLock()
        self._fields: list[tuple[int, Image.Image]] | None = None
        self._motion: dict[int, Any] = {}
        self._cells: OrderedDict[tuple[int, int, tuple[int, ...] | None], RadarCell] = OrderedDict()

    @property
    def times(self) -> tuple[int, ...]:
        """Frame times, oldest first."""
        return tuple(stamp for stamp, _ in self.frames)

    def for_cell(self, width: int, height: int, times: Sequence[int] | None = None) -> RadarCell:
        """The snapshot cropped for a ``width`` x ``height`` cell (memoized).

        ``times``: the moments to draw, in display order; a moment between
        two frames is interpolated along the rain's motion (``field_at``).
        None draws every frame as fetched.

        The snapshot's frames, basemap and offset never change, so the
        size and the moments are the whole key: every refresh until the
        next radar frame gets the same cell (and the same data URIs, so
        the widget's HTML is unchanged too). At most ``MAX_CELLS`` are
        kept.
        """
        key = (int(width), int(height), tuple(int(t) for t in times) if times else None)
        with self._lock:
            if (cell := self._cells.get(key)) is None:
                cell = self._cells[key] = self._build_cell(*key)
                while len(self._cells) > MAX_CELLS:
                    self._cells.popitem(last=False)
            else:
                self._cells.move_to_end(key)
            return cell

    def fields(self) -> list[tuple[int, Image.Image]]:
        """Each readable frame's ``FIELD_PX`` dBZ field around home (decoded once)."""
        with self._lock:
            if self._fields is None:
                fields = []
                for stamp, data in self.frames:
                    try:
                        region = _home_region(data, self.offset)
                    except Exception as err:  # a corrupt frame costs itself only
                        _LOGGER.debug("Skipping unreadable radar frame %s: %s", stamp, err)
                        continue
                    fields.append((stamp, decode_field(region, self.scheme)))
                self._fields = fields
            return self._fields

    def field_at(self, stamp: int) -> Image.Image | None:
        """The dBZ field at ``stamp``: a frame, or the rain moved part-way to the next.

        Outside the frames' span, the nearest end frame. Without numpy, the
        nearest frame.
        """
        fields = self.fields()
        if not fields:
            return None
        times = [t for t, _ in fields]
        if stamp <= times[0]:
            return fields[0][1]
        if stamp >= times[-1]:
            return fields[-1][1]
        i = bisect.bisect_right(times, stamp) - 1
        (t0, a), (t1, b) = fields[i], fields[i + 1]
        fraction = (stamp - t0) / (t1 - t0)
        if fraction == 0:
            return a
        if not radar_motion.AVAILABLE:
            return a if fraction < 0.5 else b
        with self._lock:
            motion = self._motion.get(t0)
            if motion is None:
                motion = self._motion[t0] = radar_motion.image_flow(a, b)
        return radar_motion.image_morph(a, b, motion, fraction)

    def _build_cell(self, width: int, height: int, times: tuple[int, ...] | None) -> RadarCell:
        src_w, src_h = cell_source_size(width, height)
        center = REGION_PX / 2
        wanted = times if times is not None else tuple(t for t, _ in self.fields())
        frames = []
        for stamp in wanted:
            field = self.field_at(stamp)
            if field is None:
                continue
            crop = _crop_centered(field, FIELD_PX / 2, FIELD_PX / 2, src_w, src_h)
            frames.append((stamp, _png_uri(colorize(crop))))
        base_uri = labels_uri = None
        if self.base is not None:
            base_uri = _png_uri(
                _crop_centered(self.base.convert("RGB"), center, center, src_w, src_h)
            )
        if self.labels is not None:
            labels_uri = _png_uri(
                _crop_centered(self.labels.convert("RGBA"), center, center, src_w, src_h)
            )
        return RadarCell(
            frames=tuple(frames), base_uri=base_uri, labels_uri=labels_uri, src_size=(src_w, src_h)
        )


def stitch_basemap(
    tiles: Sequence[tuple[int, int, bytes]], width: int = REGION_PX, height: int = REGION_PX
) -> Image.Image:
    """Paste basemap tiles (``(left, top, image bytes)``) into one RGBA box (blocking)."""
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for left, top, data in tiles:
        with Image.open(io.BytesIO(data)) as tile:
            if tile.size != (BASEMAP_TILE_PX, BASEMAP_TILE_PX):
                raise ValueError(f"unexpected basemap tile size {tile.size}")
            layer = tile.convert("RGBA")
        # Tiles never overlap: a plain paste (clipped at the edges) is exact
        canvas.paste(layer, (left, top))
    return canvas


# --- next-hour forecast ------------------------------------------------------------

# Levels of a next-hour segment; None is a value nothing understood (muted).
DRY, RAIN_LIGHT, RAIN_MODERATE, RAIN_HEAVY = range(4)
NEXT_HOUR_MINUTES = 60

_PHRASES: dict[str, int] = {
    # Météo-France's 1_hour_forecast
    "temps sec": DRY,
    "pluie faible": RAIN_LIGHT,
    "pluie modérée": RAIN_MODERATE,
    "pluie forte": RAIN_HEAVY,
}
_MINUTE_KEY = re.compile(r"^\s*(\d{1,3})(?:\s*(?:min|mn|m)\b.*)?\s*$", re.IGNORECASE)


def _rate_level(rate: float) -> int | None:
    """A precipitation rate (mm/h) as a level (light < 2.5 <= moderate < 7.6 <= heavy)."""
    if math.isnan(rate) or rate < 0:
        return None
    if rate < 0.1:
        return DRY
    if rate < 2.5:
        return RAIN_LIGHT
    return RAIN_MODERATE if rate < 7.6 else RAIN_HEAVY


def _value_level(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return _rate_level(float(value))
    if isinstance(value, str):
        text = value.strip().lower()
        if text in _PHRASES:
            return _PHRASES[text]
        try:
            return _rate_level(float(text.replace(",", ".")))
        except ValueError:
            return None
    return None


def _minute_of(key: Any) -> int | None:
    if isinstance(key, int) and not isinstance(key, bool):
        return key
    if isinstance(key, str) and (match := _MINUTE_KEY.match(key)):
        return int(match.group(1))
    return None


def parse_next_hour(value: Any) -> list[tuple[int, int, int | None]]:
    """A next-hour forecast attribute as ``(start min, end min, level)`` segments.

    Understands a dict of minute labels to phrases (Météo-France's
    ``1_hour_forecast``: ``{"0 min": "Temps sec", "5 min": "Pluie
    faible", ...}``), a dict of minutes to mm/h numbers, a list of mm/h
    numbers spread evenly over the hour, and a JSON string of any of
    those. A value it doesn't understand gets level None; anything else
    unusable yields no segments.
    """
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return []
    points: list[tuple[int, int | None]] = []
    if isinstance(value, dict):
        items = list(value.items())
        minutes = [_minute_of(key) for key, _ in items]
        if any(minute is None for minute in minutes):
            # Keys we can't place in time: keep their order, evenly spaced
            minutes = [round(i * NEXT_HOUR_MINUTES / len(items)) for i in range(len(items))]
        points = [
            (minute, _value_level(item))
            for minute, (_, item) in zip(minutes, items, strict=True)
            if minute is not None
        ]
    elif isinstance(value, list | tuple):
        if not value:
            return []
        span = NEXT_HOUR_MINUTES / len(value)
        points = [(round(i * span), _value_level(item)) for i, item in enumerate(value)]
    else:
        return []

    points = sorted(
        ((m, level) for m, level in points if 0 <= m < NEXT_HOUR_MINUTES), key=lambda p: p[0]
    )
    segments: list[tuple[int, int, int | None]] = []
    for i, (start, level) in enumerate(points):
        end = points[i + 1][0] if i + 1 < len(points) else NEXT_HOUR_MINUTES
        if end > start:
            segments.append((start, end, level))
    return segments
