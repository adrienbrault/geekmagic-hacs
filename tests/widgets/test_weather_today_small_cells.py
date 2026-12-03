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
from custom_components.geekmagic.widgets.base import WidgetConfig
from custom_components.geekmagic.widgets.state import EntityState, WidgetState
from custom_components.geekmagic.widgets.theme import THEMES
from custom_components.geekmagic.widgets.weather import (
    WeatherWidget,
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
