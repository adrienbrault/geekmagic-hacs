"""The Python-side mirror of the cell document's geometry (``_cellkit``).

``chrome_inset`` reads the themes' ``.root`` chrome out of their CSS, so
a theme that spells its padding as a shorthand is the case worth pinning:
``padding: 5px 3px 3px`` is *not* 5px on every side, and reading only the
first value budgets 2px too little horizontally and 1px too little
vertically on minimal and ink — enough for a fitted caption to run into
the cell edge.
"""

from __future__ import annotations

import pytest

from custom_components.geekmagic.htmldoc import CellContext
from custom_components.geekmagic.widgets._cellkit import cell_inner, chrome_inset
from custom_components.geekmagic.widgets.theme import (
    THEME_BRUTAL,
    THEME_INK,
    THEME_MINIMAL,
    THEME_RETRO,
    THEME_STANDBY,
    THEME_WATCHOS,
    Theme,
)


@pytest.mark.parametrize(
    ("theme", "inset"),
    [
        pytest.param(THEME_WATCHOS, (0.0, 0.0), id="chromeless"),
        pytest.param(THEME_STANDBY, (4.0, 4.0), id="one-value"),
        pytest.param(THEME_RETRO, (6.0, 6.0), id="border-plus-padding"),
        pytest.param(THEME_BRUTAL, (4.0, 4.0), id="border-plus-two-px-padding"),
        pytest.param(THEME_MINIMAL, (3.0, 4.0), id="minimal-shorthand"),
        pytest.param(THEME_INK, (3.0, 4.0), id="ink-shorthand"),
    ],
)
def test_chrome_inset(theme, inset):
    """(horizontal, vertical) px each side of a cell the theme's chrome eats."""
    assert chrome_inset(theme) == inset


@pytest.mark.parametrize(
    ("css", "inset"),
    [
        pytest.param("padding: 5px", (5.0, 5.0), id="one"),
        pytest.param("padding: 5px 3px", (3.0, 5.0), id="two"),
        pytest.param("padding: 5px 3px 3px", (3.0, 4.0), id="three"),
        pytest.param("padding: 5px 3px 3px 7px", (5.0, 4.0), id="four"),
        pytest.param("padding: 4px; border: 1px solid #000", (5.0, 5.0), id="border-adds"),
        pytest.param("border: 1px solid #000", (1.0, 1.0), id="border-only"),
        pytest.param("", (0.0, 0.0), id="none"),
    ],
)
def test_padding_shorthand_arity(css, inset):
    """1 to 4 values, plus a border, each pad the sides CSS says they do."""
    assert chrome_inset(Theme(name="shorthand", chrome_css=f".root {{ {css} }}")) == inset


def test_cell_inner_budgets_the_two_axes_separately():
    """A shorthand's sides land on the axis they belong to, not both."""
    ctx = CellContext(width=100, height=60, slot_index=0, theme=THEME_MINIMAL)
    assert cell_inner(ctx) == (94.0, 52.0)
