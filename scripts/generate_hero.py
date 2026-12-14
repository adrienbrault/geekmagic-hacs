#!/usr/bin/env python3
"""Light current dashboard samples on the README's dual-device photo.

The README opens on a side-by-side photo of a SmallTV-Max (480x272) and a
SmallTV cube (240x240). ``scripts/hero/screen-off.jpg`` is that photo with both
screens switched off, and this script lights each screen with its rendered
sample so the hero always reflects what the integration draws today.

``update_samples.py`` runs it after the other generators, so CI refreshes
``samples/hero.png`` whenever either sample changes. To try other samples:

    uv run python scripts/generate_hero.py \
        --sample samples/21_overview.png \
        --max-sample samples/smalltv_max_overview.png \
        -o /tmp/hero.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.sample_io import save_sample  # noqa: E402

PHOTO = ROOT / "scripts" / "hero" / "screen-off.jpg"
DEFAULT_SAMPLE = ROOT / "samples" / "21_overview.png"
DEFAULT_MAX_SAMPLE = ROOT / "samples" / "smalltv_max_overview.png"
OUTPUT = ROOT / "samples" / "hero.png"
SIZE = 900  # output width in px (height preserves photo aspect ratio)

# SmallTV cube glass window (TL, TR, BR, BL) in PHOTO (1740x1100)
WINDOW = ((1334.5, 534.6), (1614.2, 542.5), (1607.2, 819.4), (1326.1, 806.0))
# Cube LCD panel inside WINDOW: left, top, side (square)
LCD = (0.025, 0.032, 0.946)

# SmallTV-Max glass window (TL, TR, BR, BL) in PHOTO (1740x1100)
MAX_WINDOW = ((101.3, 228.3), (1215.8, 220.3), (1200.8, 889.8), (140.4, 927.0))
# SmallTV-Max 480x272 LCD panel inside MAX_WINDOW: left, top, width, height
# Solved directly from the photographed Front Door widget's four corners.
MAX_LCD = (0.0465, 0.0488, 0.9075, 0.8082)

GAMMA = 2.2
EXPOSURE = 0.95  # the panel's white against the photo's exposure
SOFTEN = 0.85  # px: the photo's focus on the screen
HALATION = ((3.0, 0.30), (16.0, 0.04))  # (blur radius px, strength)
BACKLIGHT = (0.0001, 0.0002, 0.0006)  # linear RGB the lit panel adds to black
GLASS_UNDER_LIGHT = 0.65  # the glass's brightness once the panel is lit
GRAIN = 0.004
SEED = 7


def homography(src: list[tuple[float, float]], dst: list[tuple[float, float]]) -> np.ndarray:
    """The 3x3 projective map taking the four points ``src`` to ``dst``."""
    rows, rhs = [], []
    for (x, y), (u, v) in zip(src, dst, strict=True):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        rhs += [u, v]
    h = np.linalg.solve(np.array(rows, float), np.array(rhs, float))
    return np.append(h, 1).reshape(3, 3)


def _apply(h: np.ndarray, x: float, y: float) -> tuple[float, float]:
    u, v, w = h @ np.array([x, y, 1.0])
    return float(u / w), float(v / w)


def _quad_in_window(
    window: tuple[tuple[float, float], ...],
    rect: tuple[float, float, float, float],
) -> list[tuple[float, float]]:
    """Map normalized ``(left, top, width, height)`` inside ``window`` to photo coordinates."""
    plane_to_photo = homography([(0, 0), (1, 0), (1, 1), (0, 1)], list(window))
    left, top, width, height = rect
    box = [
        (left, top),
        (left + width, top),
        (left + width, top + height),
        (left, top + height),
    ]
    return [_apply(plane_to_photo, u, v) for u, v in box]


def lcd_corners() -> list[tuple[float, float]]:
    """The SmallTV cube panel's corners in the photo (TL, TR, BR, BL)."""
    left, top, side = LCD
    return _quad_in_window(WINDOW, (left, top, side, side))


def max_lcd_corners() -> list[tuple[float, float]]:
    """The SmallTV-Max panel's corners in the photo (TL, TR, BR, BL)."""
    return _quad_in_window(MAX_WINDOW, MAX_LCD)


def _linear(img: Image.Image) -> np.ndarray:
    return (np.asarray(img, np.float32) / 255) ** GAMMA


def _window_mask(photo: Image.Image, window: tuple[tuple[float, float], ...]) -> Image.Image:
    """Where light from a panel reaches the camera: the window's dark glass."""
    poly = Image.new("L", photo.size, 0)
    ImageDraw.Draw(poly).polygon(list(window), fill=255)
    poly = poly.filter(ImageFilter.MaxFilter(5))
    glass = photo.convert("L").point(lambda v: 255 if v < 90 else 0)
    mask = ImageChops.multiply(poly, glass).filter(ImageFilter.MedianFilter(5))
    return mask.filter(ImageFilter.GaussianBlur(0.8))


def _panel_light(
    photo: Image.Image,
    sample: Image.Image,
    window: tuple[tuple[float, float], ...],
    corners: list[tuple[float, float]],
) -> tuple[np.ndarray, np.ndarray]:
    """Warp ``sample`` onto ``corners`` and compute its linear light + glass mask."""
    frame = sample.convert("RGB")
    fw, fh = frame.width * 4, frame.height * 4
    frame = frame.resize((fw, fh), Image.Resampling.LANCZOS)
    photo_to_frame = homography(corners, [(0, 0), (fw, 0), (fw, fh), (0, fh)])
    on_glass = frame.transform(
        photo.size,
        Image.Transform.PERSPECTIVE,
        tuple(photo_to_frame.flatten()[:8]),
        Image.Resampling.BICUBIC,
        fillcolor=(0, 0, 0),
    )

    mask = _window_mask(photo, window)
    inside = np.asarray(mask, np.float32)[..., None] / 255
    near = np.asarray(mask.filter(ImageFilter.GaussianBlur(6)), np.float32)[..., None] / 255
    panel = Image.new("L", photo.size, 0)
    ImageDraw.Draw(panel).polygon(corners, fill=255)
    lit = np.asarray(panel.filter(ImageFilter.GaussianBlur(1.5)), np.float32)[..., None] / 255

    light = _linear(on_glass.filter(ImageFilter.GaussianBlur(SOFTEN))) * EXPOSURE
    light = light + np.array(BACKLIGHT, np.float32) * lit
    halo = sum(
        strength * _linear(on_glass.filter(ImageFilter.GaussianBlur(radius)))
        for radius, strength in HALATION
    )
    return light * inside + halo * np.maximum(inside, 0.5 * near), inside


def render_hero(
    sample: Image.Image,
    photo: Image.Image | None = None,
    max_sample: Image.Image | None = None,
) -> Image.Image:
    """The dual-device photo with ``max_sample`` on SmallTV-Max and ``sample`` on the cube."""
    if photo is None:
        with Image.open(PHOTO) as opened:
            photo = opened.convert("RGB")
    photo = photo.convert("RGB")

    if max_sample is None and DEFAULT_MAX_SAMPLE.exists():
        with Image.open(DEFAULT_MAX_SAMPLE) as opened:
            max_sample = opened.convert("RGB")

    total_light, total_inside = _panel_light(photo, sample, WINDOW, lcd_corners())
    if max_sample is not None:
        max_light, max_inside = _panel_light(photo, max_sample, MAX_WINDOW, max_lcd_corners())
        total_light = total_light + max_light
        total_inside = np.maximum(total_inside, max_inside)

    glass = _linear(photo) * (1 - (1 - GLASS_UNDER_LIGHT) * total_inside)
    out = glass + total_light
    noise = np.random.default_rng(SEED).standard_normal(out.shape).astype(np.float32)
    out = out + noise * GRAIN * np.sqrt(total_light)
    out = np.clip(out, 0, 1) ** (1 / GAMMA)
    composite = Image.fromarray((out * 255 + 0.5).astype(np.uint8))
    out_h = round(SIZE * photo.height / photo.width)
    return composite.resize((SIZE, out_h), Image.Resampling.LANCZOS)


def main(
    sample: Path = DEFAULT_SAMPLE,
    output: Path = OUTPUT,
    max_sample: Path = DEFAULT_MAX_SAMPLE,
) -> None:
    """Write the hero for ``sample`` + ``max_sample`` to ``output``."""
    with Image.open(sample) as cube_frame:
        max_frame: Image.Image | None = None
        if max_sample.exists():
            with Image.open(max_sample) as opened:
                max_frame = opened.convert("RGB")
        save_sample(render_hero(cube_frame, max_sample=max_frame), output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--sample", type=Path, default=DEFAULT_SAMPLE, help="a 240x240 render")
    parser.add_argument(
        "--max-sample",
        type=Path,
        default=DEFAULT_MAX_SAMPLE,
        help="a 480x272 SmallTV-Max render",
    )
    parser.add_argument("-o", "--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    main(args.sample, args.output, args.max_sample)
