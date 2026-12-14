"""Motion between radar frames, for smooth in-between images (HA-free).

The radar is published every 10 minutes; a few seconds of animation
replaying two hours of it jumps between frames. This module estimates
how the rain moved from one frame to the next and draws the frames in
between by moving both neighbours part of the way and blending them,
the way radar apps "smooth" their playback. It only interpolates
between observed frames: nothing here forecasts.

- ``flow``: a dense motion field from one intensity field to the next:
  phase correlation on overlapping blocks (sub-pixel), outliers pulled
  toward the field's median motion, then bilinear upsampling.
- ``morph``: the field at a fraction of the way between two frames.
- ``image_flow`` / ``image_morph``: the same on "L" images (what
  ``radar_tiles`` holds), so numpy stays inside this module.

numpy is optional at import time (Home Assistant ships it, but the
integration doesn't declare it): ``AVAILABLE`` is False without it, and
callers fall back to the nearest observed frame.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from PIL import Image

try:
    import numpy as np
except ImportError:  # pragma: no cover - numpy ships with Home Assistant
    AVAILABLE = False
else:
    AVAILABLE = True

# Blocks of this many pixels, this far apart, each give one motion vector
BLOCK = 96
STEP = 48
# A block needs this share of echo pixels in both frames to be measured
MIN_ECHO_SHARE = 0.04


def _smooth3(grid: Any) -> Any:
    """A 3x3 box average of a small grid (edges replicated)."""
    padded = np.pad(grid, 1, mode="edge")
    rows, cols = grid.shape
    total = sum(padded[dy : dy + rows, dx : dx + cols] for dy in range(3) for dx in range(3))
    return total / 9.0


@lru_cache(maxsize=8)
def _hann_window(rows: int, cols: int) -> Any:
    """The 2-D Hann window of a block, float32.

    Every block of one ``flow`` is the same size, so this is built once
    and reused; float32 keeps the phase correlation on the block's own
    precision instead of upcasting each one to float64.
    """
    return np.outer(np.hanning(rows), np.hanning(cols)).astype(np.float32)


@lru_cache(maxsize=8)
def _grid(height: int, width: int) -> tuple[Any, Any]:
    """A field's pixel coordinate grids, float32.

    ``warp`` rebuilds them for every in-between frame (twice per frame
    pair); a radar cell morphs a handful of them per render.
    """
    yy, xx = np.mgrid[0:height, 0:width]
    return yy.astype(np.float32), xx.astype(np.float32)


def _phase_shift(a: Any, b: Any) -> tuple[float, float]:
    """The (dx, dy) shift that moves block ``a`` onto block ``b``, sub-pixel."""
    rows, cols = a.shape
    window = _hann_window(rows, cols)
    fa = np.fft.fft2((a - a.mean()) * window)
    fb = np.fft.fft2((b - b.mean()) * window)
    cross = fb * np.conj(fa)
    cross /= np.abs(cross) + 1e-9
    surface = np.fft.ifft2(cross).real
    iy, ix = np.unravel_index(int(np.argmax(surface)), surface.shape)

    def refine(center: int, size: int, value: Any) -> float:
        left, mid, right = value((center - 1) % size), value(center), value((center + 1) % size)
        curve = left - 2 * mid + right
        offset = 0.5 * (left - right) / curve if curve else 0.0
        shift = center + offset
        return shift - size if shift > size / 2 else shift

    fy = refine(int(iy), rows, lambda k: surface[k, ix])
    fx = refine(int(ix), cols, lambda k: surface[iy, k])
    return float(fx), float(fy)


def flow(a: Any, b: Any) -> Any:
    """Dense motion (H, W, 2) from field ``a`` to field ``b``, in pixels.

    Blocks without enough rain in both frames take the median motion of
    those that have it (or none at all on a dry map).
    """
    height, width = a.shape
    block = min(BLOCK, height, width)
    step = max(1, min(STEP, block // 2))
    ys = list(range(0, height - block + 1, step))
    xs = list(range(0, width - block + 1, step))
    vectors = np.full((len(ys), len(xs), 2), np.nan, dtype=np.float32)
    limit = block / 3
    for i, y in enumerate(ys):
        for j, x in enumerate(xs):
            pa = a[y : y + block, x : x + block]
            pb = b[y : y + block, x : x + block]
            if (pa > 0).mean() < MIN_ECHO_SHARE or (pb > 0).mean() < MIN_ECHO_SHARE:
                continue
            dx, dy = _phase_shift(pa, pb)
            if abs(dx) < limit and abs(dy) < limit:
                vectors[i, j] = (dx, dy)
    measured = ~np.isnan(vectors[..., 0])
    median = np.median(vectors[measured], axis=0) if measured.any() else np.zeros(2)
    vectors[~measured] = median
    vectors = 0.5 * vectors + 0.5 * np.stack(
        [_smooth3(vectors[..., 0]), _smooth3(vectors[..., 1])], axis=-1
    )
    return _upsample(vectors, ys, xs, block, (height, width))


def _upsample(
    vectors: Any, ys: list[int], xs: list[int], block: int, shape: tuple[int, int]
) -> Any:
    """Bilinear interpolation of block vectors (at block centres) to every pixel."""
    height, width = shape
    cy = np.asarray(ys, dtype=float) + block / 2
    cx = np.asarray(xs, dtype=float) + block / 2
    fy = np.interp(np.arange(height), cy, np.arange(len(cy))).astype(np.float32)
    fx = np.interp(np.arange(width), cx, np.arange(len(cx))).astype(np.float32)
    y0 = np.floor(fy).astype(np.int32)
    x0 = np.floor(fx).astype(np.int32)
    y1 = np.minimum(y0 + 1, len(cy) - 1)
    x1 = np.minimum(x0 + 1, len(cx) - 1)
    wy = (fy - y0)[:, None, None]
    wx = (fx - x0)[None, :, None]
    top = vectors[y0][:, x0] * (1 - wx) + vectors[y0][:, x1] * wx
    bottom = vectors[y1][:, x0] * (1 - wx) + vectors[y1][:, x1] * wx
    return top * (1 - wy) + bottom * wy


def warp(field: Any, motion: Any, fraction: float) -> Any:
    """``field`` carried ``fraction`` of the way along ``motion`` (bilinear, backward)."""
    height, width = field.shape
    yy, xx = _grid(height, width)
    sx = np.clip(xx - fraction * motion[..., 0], 0, width - 1.001)
    sy = np.clip(yy - fraction * motion[..., 1], 0, height - 1.001)
    x0 = sx.astype(np.int32)
    y0 = sy.astype(np.int32)
    wx = sx - x0
    wy = sy - y0
    top = field[y0, x0] * (1 - wx) + field[y0, x0 + 1] * wx
    bottom = field[y0 + 1, x0] * (1 - wx) + field[y0 + 1, x0 + 1] * wx
    return top * (1 - wy) + bottom * wy


def morph(a: Any, b: Any, motion: Any, fraction: float) -> Any:
    """The field ``fraction`` of the way from ``a`` to ``b`` (``motion`` = ``flow(a, b)``)."""
    if fraction <= 0:
        return a
    if fraction >= 1:
        return b
    return (1 - fraction) * warp(a, motion, fraction) + fraction * warp(b, motion, fraction - 1)


def image_flow(a: Image.Image, b: Image.Image) -> Any:
    """``flow`` between two "L" fields."""
    return flow(np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32))


def image_morph(a: Image.Image, b: Image.Image, motion: Any, fraction: float) -> Image.Image:
    """``morph`` of two "L" fields, as an "L" field."""
    mixed = morph(
        np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32), motion, fraction
    )
    return Image.fromarray(np.clip(np.rint(mixed), 0, 255).astype(np.uint8), "L")
