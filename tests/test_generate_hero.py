"""The README's dual-device photo: samples lit on both photographed screens."""

from __future__ import annotations

import pytest
from PIL import Image, ImageChops

from scripts.generate_hero import (
    MAX_WINDOW,
    PHOTO,
    ROOT,
    SIZE,
    WINDOW,
    lcd_corners,
    max_lcd_corners,
    render_hero,
)


def _render(name: str, max_name: str = "smalltv_max_overview") -> Image.Image:
    with (
        Image.open(ROOT / "samples" / f"{name}.png") as frame,
        Image.open(ROOT / "samples" / f"{max_name}.png") as max_frame,
    ):
        return render_hero(frame, max_sample=max_frame)


@pytest.fixture(scope="module")
def heroes() -> tuple[Image.Image, Image.Image]:
    return _render("02_smart_home"), _render("03_weather")


def test_only_the_cube_screen_changes(heroes: tuple[Image.Image, Image.Image]) -> None:
    """Changing the 240x240 sample only changes what the cube window shows."""
    smart_home, weather = heroes
    with Image.open(PHOTO) as photo:
        expected_h = round(SIZE * photo.height / photo.width)
        scale = SIZE / photo.width
    assert smart_home.size == weather.size == (SIZE, expected_h)
    xs = [x * scale for x, _ in WINDOW]
    ys = [y * scale for _, y in WINDOW]
    changed = ImageChops.difference(smart_home, weather).getbbox()
    assert changed is not None
    left, top, right, bottom = changed
    assert left >= min(xs) - 6 and top >= min(ys) - 6
    assert right <= max(xs) + 6 and bottom <= max(ys) + 6


def test_only_the_max_screen_changes() -> None:
    """Changing the 480x272 sample only changes what the SmallTV-Max window shows."""
    with (
        Image.open(ROOT / "samples" / "21_overview.png") as cube,
        Image.open(ROOT / "samples" / "smalltv_max_overview.png") as max_a,
    ):
        max_b = Image.new("RGB", (480, 272), (20, 120, 220))
        hero_a = render_hero(cube, max_sample=max_a)
        hero_b = render_hero(cube, max_sample=max_b)
    with Image.open(PHOTO) as photo:
        scale = SIZE / photo.width
    xs = [x * scale for x, _ in MAX_WINDOW]
    ys = [y * scale for _, y in MAX_WINDOW]
    changed = ImageChops.difference(hero_a, hero_b).getbbox()
    assert changed is not None
    left, top, right, bottom = changed
    assert left >= min(xs) - 6 and top >= min(ys) - 6
    assert right <= max(xs) + 6 and bottom <= max(ys) + 6


def test_same_sample_same_pixels(heroes: tuple[Image.Image, Image.Image]) -> None:
    """Deterministic, so a regeneration only differs when a sample does."""
    assert ImageChops.difference(heroes[0], _render("02_smart_home")).getbbox() is None


def test_both_panels_sit_inside_their_windows() -> None:
    """Both LCD quads sit cleanly inside their respective dark glass windows."""
    for corners, window in ((lcd_corners(), WINDOW), (max_lcd_corners(), MAX_WINDOW)):
        (tl, tr, br, bl) = corners
        (wtl, wtr, wbr, wbl) = window
        assert tl[0] > wtl[0] and tl[1] > wtl[1]
        assert tr[0] < wtr[0] and tr[1] > wtr[1]
        assert br[0] < wbr[0] and br[1] < wbr[1]
        assert bl[0] > wbl[0] and bl[1] < wbl[1]
