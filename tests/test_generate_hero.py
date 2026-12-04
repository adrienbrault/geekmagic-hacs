"""The README's device photo: a sample lit on the photographed screen."""

from __future__ import annotations

import pytest
from PIL import Image, ImageChops

from scripts.generate_hero import PHOTO, ROOT, SIZE, WINDOW, lcd_corners, render_hero


def _render(name: str) -> Image.Image:
    with Image.open(ROOT / "samples" / f"{name}.png") as frame:
        return render_hero(frame)


@pytest.fixture(scope="module")
def heroes() -> tuple[Image.Image, Image.Image]:
    return _render("02_smart_home"), _render("03_weather")


def test_only_the_screen_changes(heroes: tuple[Image.Image, Image.Image]) -> None:
    """Another sample changes what the window shows, and nothing else."""
    smart_home, weather = heroes
    assert smart_home.size == weather.size == (SIZE, SIZE)
    with Image.open(PHOTO) as photo:
        scale = SIZE / photo.width
    xs = [x * scale for x, _ in WINDOW]
    ys = [y * scale for _, y in WINDOW]
    changed = ImageChops.difference(smart_home, weather).getbbox()
    assert changed is not None
    left, top, right, bottom = changed
    # A few pixels of halation may reach past the window's edge
    assert left >= min(xs) - 6 and top >= min(ys) - 6
    assert right <= max(xs) + 6 and bottom <= max(ys) + 6


def test_same_sample_same_pixels(heroes: tuple[Image.Image, Image.Image]) -> None:
    """Deterministic, so a regeneration only differs when the sample does."""
    assert ImageChops.difference(heroes[0], _render("02_smart_home")).getbbox() is None


def test_the_panel_sits_in_the_window() -> None:
    """Inside the window, but for the last rows under the frame's lower lip."""
    (tl, tr, br, bl) = lcd_corners()
    (wtl, wtr, wbr, wbl) = WINDOW
    assert tl[0] > wtl[0] and tl[1] > wtl[1]
    assert tr[0] < wtr[0] and tr[1] > wtr[1]
    assert br[0] < wbr[0] and bl[0] > wbl[0]
    # Hidden: at most a few of the panel's 240 rows
    side = bl[1] - tl[1]
    assert 0 < bl[1] - wbl[1] < 5 * side / 240
