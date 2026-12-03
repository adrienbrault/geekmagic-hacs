#!/usr/bin/env python3
"""Light a current dashboard sample on the README's device photo.

The README opens on a photo of a SmallTV Ultra. What its screen shows is
not the photo's: ``scripts/hero/screen-off.jpg`` is that photo with the
screen switched off (the glass and its reflections kept, the old frame
painted out), and this script lights it with a sample render, so the
photo always shows what the integration draws today.

``update_samples.py`` runs it after the other generators, so CI refreshes
``samples/hero.png`` whenever the sample changes. To try another sample:

    uv run python scripts/generate_hero.py --sample samples/03_weather.png -o /tmp/hero.png

How the screen is put in the photo:

* Perspective: ``WINDOW`` is the glass window's corners in the photo, and
  ``LCD`` the panel's square in that window's plane. Both were measured on
  the frame the photo was taken with (a 2x3 grid, tiles 3px in from the
  panel's edges and 8px apart), so the panel sits where the real one is,
  its last few rows hidden under the frame like on the device.
* Light: the frame is added to the glass in linear light (an LCD emits;
  the glass keeps what it reflects), softened to the photo's focus, with a
  little halation around bright pixels and the faint glow of the backlight.
* Deterministic: fixed noise seed, so the output only changes when the
  sample does.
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
# A different kind of widget in every cell
DEFAULT_SAMPLE = ROOT / "samples" / "21_overview.png"
OUTPUT = ROOT / "samples" / "hero.png"
SIZE = 600  # the README shows it 260px wide: 2x and some

# The glass window's corners in PHOTO (TL, TR, BR, BL), fitted to its edges
WINDOW = ((443.9, 315.1), (1302.9, 290.4), (1360.9, 1162.2), (495.0, 1211.6))
# The panel in the window's plane, as fractions of the window: left, top, side
LCD = (0.010667, 0.063, 0.948833)

GAMMA = 2.2
EXPOSURE = 0.95  # the panel's white against the photo's exposure
SOFTEN = 0.9  # px: the photo's focus on the screen
HALATION = ((3.0, 0.35), (18.0, 0.05))  # (blur radius px, strength)
BACKLIGHT = (0.0001, 0.0002, 0.0006)  # linear RGB the lit panel adds to black
GLASS_UNDER_LIGHT = 0.6  # the glass's brightness once the panel is lit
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


def lcd_corners() -> list[tuple[float, float]]:
    """The panel's corners in the photo (TL, TR, BR, BL)."""
    plane_to_photo = homography([(0, 0), (1, 0), (1, 1), (0, 1)], list(WINDOW))
    left, top, side = LCD
    square = [(left, top), (left + side, top), (left + side, top + side), (left, top + side)]
    return [_apply(plane_to_photo, u, v) for u, v in square]


def _linear(img: Image.Image) -> np.ndarray:
    return (np.asarray(img, np.float32) / 255) ** GAMMA


def _window_mask(photo: Image.Image) -> Image.Image:
    """Where light from the panel reaches the camera: the window's dark glass.

    The window's rounded corners and the frame's lip over the panel's last
    rows are the photo's own, read from it (the frame is light, the glass
    nearly black).
    """
    window = Image.new("L", photo.size, 0)
    ImageDraw.Draw(window).polygon(list(WINDOW), fill=255)
    window = window.filter(ImageFilter.MaxFilter(5))
    glass = photo.convert("L").point(lambda v: 255 if v < 90 else 0)
    mask = ImageChops.multiply(window, glass).filter(ImageFilter.MedianFilter(5))
    return mask.filter(ImageFilter.GaussianBlur(0.8))


def render_hero(sample: Image.Image, photo: Image.Image | None = None) -> Image.Image:
    """The device photo with ``sample`` (a device frame) on its screen."""
    if photo is None:
        with Image.open(PHOTO) as opened:
            photo = opened.convert("RGB")
    photo = photo.convert("RGB")
    frame = sample.convert("RGB")
    # Upscale first so the perspective warp samples a smooth image
    side = frame.width * 4
    frame = frame.resize((side, side), Image.Resampling.LANCZOS)
    corners = lcd_corners()
    photo_to_frame = homography(corners, [(0, 0), (side, 0), (side, side), (0, side)])
    on_glass = frame.transform(
        photo.size,
        Image.Transform.PERSPECTIVE,
        tuple(photo_to_frame.flatten()[:8]),
        Image.Resampling.BICUBIC,
        fillcolor=(0, 0, 0),
    )

    mask = _window_mask(photo)
    inside = np.asarray(mask, np.float32)[..., None] / 255
    # Halation spills a little past the window's edge, as it does on the lens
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
    light = light * inside + halo * np.maximum(inside, 0.5 * near)

    # A camera exposing for a lit screen renders the glass around it darker
    glass = _linear(photo) * (1 - (1 - GLASS_UNDER_LIGHT) * inside)
    out = glass + light
    noise = np.random.default_rng(SEED).standard_normal(out.shape).astype(np.float32)
    out = out + noise * GRAIN * np.sqrt(light)
    out = np.clip(out, 0, 1) ** (1 / GAMMA)
    composite = Image.fromarray((out * 255 + 0.5).astype(np.uint8))
    return composite.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def main(sample: Path = DEFAULT_SAMPLE, output: Path = OUTPUT) -> None:
    """Write the hero for ``sample`` to ``output``, unless it already shows it."""
    with Image.open(sample) as frame:
        save_sample(render_hero(frame), output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--sample", type=Path, default=DEFAULT_SAMPLE, help="a 240x240 render")
    parser.add_argument("-o", "--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    main(args.sample, args.output)
