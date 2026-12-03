"""Today's weather in small cells: condition, temperature, high and low.

An agent building a 2x2 "Desk" view asked for today's weather and got
neither of the two cells it tried:

* ``show_forecast: false, show_high_low: true`` drew the condition and
  the temperature but no high/low: the forecast the pair comes from was
  only fetched for the strip.
* ``show_forecast: true, forecast_days: 1`` brought the pair back as a
  one-column strip of today, repeating the condition glyph under the
  hero and squeezing both into the top of the cell.

A quadrant is ~113px square (``grid_2x2`` on the watchos theme).
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

import pytest

from custom_components.geekmagic.htmldoc import CellContext
from custom_components.geekmagic.widgets._cardfit import cell_box, chip_px
from custom_components.geekmagic.widgets._textfit import metrics_for
from custom_components.geekmagic.widgets.base import WidgetConfig
from custom_components.geekmagic.widgets.state import EntityState, WidgetState
from custom_components.geekmagic.widgets.theme import THEMES
from custom_components.geekmagic.widgets.weather import (
    WeatherWidget,
    _fitted_pair,
)

NOW = datetime(2026, 12, 3, 9, 37, tzinfo=UTC)

FORECAST = [
    {"datetime": f"2026-12-0{day}T00:00:00+00:00", "condition": c, "temperature": hi, "templow": lo}
    for day, c, hi, lo in ((3, "fog", 9.9, 3.8), (4, "rainy", 11, 6), (5, "cloudy", 8, 2))
]

# The "today" cell the agent tried first.
TODAY_NO_FORECAST = {"show_forecast": False, "show_high_low": True, "show_humidity": False}

QUADRANT = (113, 113)


def _widget(**options: Any) -> WeatherWidget:
    return WeatherWidget(
        WidgetConfig(widget_type="weather", slot=0, entity_id="weather.home", options=options)
    )


def _ctx(width: int, height: int, theme: str = "watchos") -> CellContext:
    return CellContext(width=width, height=height, slot_index=0, theme=THEMES[theme])


def _state(*, temperature: float = 4.1, forecast: list[dict] | None = None) -> WidgetState:
    entity = EntityState(
        entity_id="weather.home",
        state="fog",
        attributes={"friendly_name": "Home", "temperature": temperature, "humidity": 93},
    )
    return WidgetState(entity=entity, forecast=FORECAST if forecast is None else forecast, now=NOW)


def _render(cell: tuple[int, int], options: dict, theme: str = "watchos", **state: Any) -> str:
    fragment = _widget(**options).render_html(_ctx(*cell, theme), _state(**state))
    return fragment.rsplit("</style>", 1)[-1]  # the markup, not the scoped CSS


def _chip_texts(fragment: str) -> list[str]:
    return re.findall(r'<span class="chip">([^<]*)</span>', fragment)


# ============================================================================
# Bug 1: high/low with the forecast switched off
# ============================================================================


class TestHighLowWithoutTheStrip:
    """Show High/Low reads the forecast whether or not the strip shows."""

    @pytest.mark.parametrize(
        ("options", "needed"),
        [
            ({}, True),
            ({"show_forecast": False}, True),
            (TODAY_NO_FORECAST, True),
            ({"show_forecast": True, "show_high_low": False}, True),
            ({"show_forecast": False, "show_high_low": False}, False),
        ],
    )
    def test_needs_forecast(self, options, needed):
        """The frame fetches the forecast for the strip OR the pair."""
        assert _widget(**options).needs_forecast is needed

    @pytest.mark.parametrize("theme", ["watchos", "standby", "neon"])
    def test_quadrant_shows_condition_temperature_and_pair(self, theme):
        fragment = _render(QUADRANT, TODAY_NO_FORECAST, theme)
        assert "FOG" in fragment
        assert "4°" in fragment
        assert _chip_texts(fragment) == ["10° / 4°"]


# ============================================================================
# Narrow cells: the pair under a stacked hero
# ============================================================================


class TestNarrowCellsCarryThePair:
    """Cells under 100px wide keep the pair once they are tall enough."""

    @pytest.mark.parametrize(("width", "height"), [(73, 114), (72, 236), (77, 236)])
    def test_tall_narrow_cells_carry_the_pair(self, width, height):
        fragment = _render((width, height), TODAY_NO_FORECAST)
        assert _chip_texts(fragment) == ["10° / 4°"]

    @pytest.mark.parametrize(("width", "height"), [(73, 73), (69, 65), (76, 73), (73, 69)])
    def test_3x3_tiles_stay_icon_and_value(self, width, height):
        """A 10px line under a 73px tile's hero would halve the value."""
        fragment = _render((width, height), TODAY_NO_FORECAST)
        assert "chip" not in fragment
        assert "4°" in fragment

    @pytest.mark.parametrize("theme", ["watchos", "standby", "brutal"])
    @pytest.mark.parametrize(("width", "height"), [(72, 236), (73, 114), (100, 100), (113, 113)])
    @pytest.mark.parametrize(("high", "low"), [(9.9, 3.8), (-12, -18), (-112, -118), (104, 88)])
    def test_the_pair_never_runs_past_the_cell(self, theme, width, height, high, low):
        """It tightens, then drops: Blitz would draw it over the edge."""
        ctx = _ctx(width, height, theme)
        forecast = [{**FORECAST[0], "temperature": high, "templow": low}]
        fragment = _render((width, height), TODAY_NO_FORECAST, theme, forecast=forecast)
        room = cell_box(ctx)[0] - 1.7 * chip_px(ctx)
        for text in _chip_texts(fragment):
            assert metrics_for(ctx.theme).width(text, chip_px(ctx), "bold") <= room

    def test_wide_readings_tighten_before_they_drop(self):
        ctx = _ctx(72, 236)
        assert _fitted_pair(ctx, ["10°", "4°"]) == "10° / 4°"
        assert _fitted_pair(ctx, ["-12°", "-18°"]) == "-12°/-18°"
        assert _fitted_pair(ctx, ["-1112°", "-1118°"]) is None
