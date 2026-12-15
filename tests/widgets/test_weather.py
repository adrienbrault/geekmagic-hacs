"""Tests for WeatherWidget: forecast dates, days option, no-data fallback, and small cells."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from custom_components.geekmagic.icons import get_mdi_char, is_valid_icon
from custom_components.geekmagic.widgets._cardfit import cell_box, chip_px
from custom_components.geekmagic.widgets._textfit import metrics_for
from custom_components.geekmagic.widgets.base import WidgetConfig
from custom_components.geekmagic.widgets.state import EntityState, WidgetState
from custom_components.geekmagic.widgets.weather import (
    _NO_DATA_ICON,
    WEATHER_COLORS,
    WEATHER_ICONS,
    WEEKDAY_NAMES,
    WeatherWidget,
    _fitted_pair,
    _forecast_days,
    _parse_forecast_day_name,
)

from .conftest import ctx_for


def _widget(**options: Any) -> WeatherWidget:
    return WeatherWidget(
        WidgetConfig(widget_type="weather", slot=0, entity_id="weather.home", options=options)
    )


# ============================================================================
# Forecast day names in Home Assistant's timezone (issue #75)
# ============================================================================

MADRID = ZoneInfo("Europe/Madrid")
NEW_YORK = ZoneInfo("America/New_York")

# Thursday 15 Oct 2026, mid-morning in Madrid (CEST, UTC+2).
MADRID_NOW = datetime(2026, 10, 15, 10, 0, tzinfo=MADRID)

# Cell shapes that reach each forecast builder: day columns, rows in a
# narrow split column, and the short-cell mini strip with day names.
_DATE_CELLS = {
    "columns": (240, 240),
    "list": (111, 228),
    "mini": (224, 108),
}


def _date_state(forecast: list[dict[str, Any]], now: datetime | None) -> WidgetState:
    entity = EntityState(
        entity_id="weather.home",
        state="sunny",
        attributes={"friendly_name": "Home", "temperature": 22},
    )
    return WidgetState(entity=entity, forecast=forecast, now=now)


def _day(when: str, high: int = 20) -> dict[str, Any]:
    return {"datetime": when, "condition": "sunny", "temperature": high, "templow": 10}


# A strip of today alone gives way to today's high/low chips, so the
# entry under test is a one-day strip's tomorrow, after this placeholder.
_TODAY = _day("2026-10-13T12:00:00+00:00")


def _one_day_strip() -> WeatherWidget:
    return _widget(forecast_days=1, forecast_start_tomorrow=True)


def _labels(fragment: str) -> list[str]:
    """Weekday labels in the order the strip renders them."""
    names = {name.upper() for name in WEEKDAY_NAMES}
    found: list[tuple[int, str]] = []
    for name in names:
        start = 0
        while (pos := fragment.find(f">{name}<", start)) != -1:
            found.append((pos, name))
            start = pos + 1
    return [name for _, name in sorted(found)]


class TestWeatherForecastDates:
    """Weather forecast day names follow Home Assistant's timezone (issue #75)."""

    @pytest.mark.parametrize("cell", _DATE_CELLS.values(), ids=_DATE_CELLS.keys())
    @pytest.mark.parametrize(
        ("when", "tz", "expected"),
        [
            # AEMET / Pirate Weather: local midnight as UTC, "+00:00" or "Z".
            ("2026-10-14T22:00:00+00:00", MADRID, "THU"),
            ("2026-10-14T22:00:00Z", MADRID, "THU"),
            # The provider's own (positive) offset.
            ("2026-10-15T00:00:00+02:00", MADRID, "THU"),
            # A negative offset is an instant too: 18:00 at -04:00 is
            # Thursday 00:00 in Madrid.
            ("2026-10-14T18:00:00-04:00", MADRID, "THU"),
            # Same instant convention west of UTC.
            ("2026-10-15T04:00:00Z", NEW_YORK, "THU"),
            # Each instant gets its own UTC offset across the DST change
            # (Madrid leaves CEST on 25 Oct 2026).
            ("2026-10-24T22:00:00+00:00", MADRID, "SUN"),
            ("2026-10-25T23:00:00+00:00", MADRID, "MON"),
            # Naive values and plain dates are already local wall time.
            ("2026-10-15T00:00:00", MADRID, "THU"),
            ("2026-10-15", MADRID, "THU"),
            ("2026-10-15", NEW_YORK, "THU"),
        ],
    )
    def test_day_name_in_ha_timezone(self, when, tz, expected, cell):
        """Every builder labels the day the instant falls on in HA's timezone."""
        width, height = cell
        now = datetime(2026, 10, 15, 10, 0, tzinfo=tz)
        fragment = _one_day_strip().render_html(
            ctx_for(width, height), _date_state([_TODAY, _day(when)], now)
        )
        assert _labels(fragment) == [expected]

    def test_today_and_tomorrow_line_up_with_now(self):
        """The first entry reads as today, and "start tomorrow" begins at tomorrow."""
        forecast = [
            _day("2026-10-14T22:00:00+00:00", 21),  # Thu 15 Oct, Madrid
            _day("2026-10-15T22:00:00+00:00", 22),  # Fri
            _day("2026-10-16T22:00:00+00:00", 23),  # Sat
            _day("2026-10-17T22:00:00+00:00", 24),  # Sun
        ]
        ctx = ctx_for()
        today = MADRID_NOW.strftime("%a").upper()

        fragment = _widget().render_html(ctx, _date_state(forecast, MADRID_NOW))
        assert _labels(fragment) == [today, "FRI", "SAT"]

        fragment = _widget(forecast_start_tomorrow=True).render_html(
            ctx, _date_state(forecast, MADRID_NOW)
        )
        assert _labels(fragment) == ["FRI", "SAT", "SUN"]
        assert today not in _labels(fragment)

    @pytest.mark.parametrize(
        ("when", "expected"),
        [
            # Without a timezone the instant keeps its own offset's date.
            ("2026-10-14T22:00:00+00:00", "Wed"),
            ("2026-10-14T22:00:00Z", "Wed"),
            ("2026-10-15T00:00:00+02:00", "Thu"),
            ("2026-10-14T18:00:00-04:00", "Wed"),
            ("2026-10-15", "Thu"),
        ],
    )
    def test_day_name_without_timezone(self, when, expected):
        """No known timezone (state without ``now``): read the value as given."""
        assert _parse_forecast_day_name(when, "D1") == expected

    def test_render_without_now_keeps_value_offset(self):
        """A state with no ``now`` still renders, reading the provider's offset."""
        fragment = _one_day_strip().render_html(
            ctx_for(), _date_state([_TODAY, _day("2026-10-15T00:00:00+02:00")], None)
        )
        assert _labels(fragment) == ["THU"]

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("", "D2"),
            ("Mon", "Mon"),
            ("Tuesday", "Tue"),
            ("12345", "D2"),
            ("2026-13-45", "D2"),
            ("not a date", "not"),
        ],
    )
    def test_unparsable_values_fall_back(self, value, expected):
        """Strings that aren't dates keep the day-name / positional fallback."""
        assert _parse_forecast_day_name(value, "D2") == expected


# ============================================================================
# Forecast Days option coercion
# ============================================================================

_DAYS_NOW = datetime(2026, 5, 4, 9, 30, tzinfo=UTC)

# A fullscreen cell reaches the forecast strip (>=130px wide and tall).
_DAYS_CELL = ctx_for(224, 224, theme="watchos")

_DAYS_FORECAST = [
    {
        "datetime": f"2026-05-0{4 + i}T12:00:00+00:00",
        "temperature": 20 + i,
        "templow": 10 + i,
        "condition": "sunny",
    }
    for i in range(5)
]

_DAYS_WEATHER = EntityState(
    entity_id="weather.home",
    state="sunny",
    attributes={"friendly_name": "Home", "temperature": 21.0, "humidity": 55},
)


def _render_days(**options: Any) -> str:
    return _widget(**options).render_html(
        _DAYS_CELL, WidgetState(entity=_DAYS_WEATHER, forecast=_DAYS_FORECAST, now=_DAYS_NOW)
    )


def _columns(fragment: str) -> int:
    return fragment.count('class="wx-col"')


class TestWeatherForecastDaysOption:
    """A malformed Forecast Days option must not cost the weather cell."""

    @pytest.mark.parametrize(
        ("stored", "days"),
        [
            (3, 3),
            (3.0, 3),
            (3.5, 3),
            (2.9, 2),
            ("3", 3),
            (" 4 ", 4),
            (None, 3),
            ("", 3),
            ([], 3),
            (0, 1),
            (-2, 1),
            (99, 5),
        ],
    )
    def test_forecast_days_is_coerced_into_range(self, stored: Any, days: int) -> None:
        assert _forecast_days(stored) == days

    @pytest.mark.parametrize("stored", [3.5, "3", None, "", 99])
    def test_a_malformed_count_still_renders_the_strip(self, stored: Any) -> None:
        fragment = _render_days(forecast_days=stored)
        assert 'class="wx-col"' in fragment
        assert _columns(fragment) >= 1

    @pytest.mark.parametrize("stored", [0, -2, "1", 1.5])
    def test_a_count_below_two_renders_today_as_chips(self, stored: Any) -> None:
        """It coerces to one day: today, which the strip would only repeat."""
        fragment = _render_days(forecast_days=stored)
        assert 'class="wx-col"' not in fragment
        assert "20°" in fragment  # today's high, in its chip

    @pytest.mark.parametrize(("stored", "days"), [(3, 3), (3.5, 3), ("2", 2), (99, 5)])
    def test_the_count_decides_how_many_days_show(self, stored: Any, days: int) -> None:
        assert _columns(_render_days(forecast_days=stored)) == days

    def test_the_default_is_three_days(self) -> None:
        assert _columns(_render_days()) == 3


# ============================================================================
# Missing / unknown condition fallback (no-data glyph, never sun)
# ============================================================================

SUN = f"&#x{ord(get_mdi_char('weather-sunny')):X};"
NO_DATA = f"&#x{ord(get_mdi_char(_NO_DATA_ICON)):X};"

# Every icon the widget draws is an mdi_span whose inline style opens
# with its tint: ``<span class="wx-icon" style="color: X; ...">&#x...;``.
_ICON_SPAN = re.compile(
    r'<span class="(?:wx-icon|icon)" style="color: ([^;"]+)[^"]*">(&#x[0-9A-F]+;)</span>'
)

# Cell shapes that reach each branch: fullscreen (side by side + strip),
# a 2x2 tile (stacked + chips), a 3x3 tile (icon + value only), a narrow
# split column (forecast rows) and a short split cell (mini strip).
_NO_DATA_CELLS = {
    "fullscreen": (224, 224),
    "2x2": (108, 108),
    "3x3": (69, 69),
    "list": (111, 228),
    "mini": (224, 108),
}

_NO_DATA_FORECAST_CELLS = {k: _NO_DATA_CELLS[k] for k in ("fullscreen", "list", "mini")}


def _condition_entity(condition: str, **attrs: Any) -> EntityState:
    return EntityState(
        entity_id="weather.home",
        state=condition,
        attributes={"friendly_name": "Home", **attrs},
    )


def _icons(fragment: str) -> list[tuple[str, str]]:
    """``(tint, glyph)`` for every icon in the fragment, in order."""
    return _ICON_SPAN.findall(fragment)


class TestWeatherNoData:
    """The weather widget never paints a sun it has no reading for."""

    def test_no_data_glyph_is_in_the_embedded_font(self):
        assert is_valid_icon(_NO_DATA_ICON)

    def test_every_known_condition_has_a_tint(self):
        assert WEATHER_ICONS.keys() == WEATHER_COLORS.keys()

    @pytest.mark.parametrize("theme", ["watchos", "night"])
    @pytest.mark.parametrize("cell", _NO_DATA_CELLS.values(), ids=_NO_DATA_CELLS.keys())
    @pytest.mark.parametrize("condition", ["unavailable", "unknown", "smoky"])
    def test_condition_without_a_glyph_is_muted_not_sunny(self, condition, cell, theme):
        """Unavailable, unknown and unrecognised conditions draw the muted no-data glyph."""
        fragment = _widget().render_html(
            ctx_for(*cell, theme=theme), WidgetState(entity=_condition_entity(condition))
        )

        icons = _icons(fragment)
        assert SUN not in fragment
        assert icons[0] == ("var(--muted)", NO_DATA)

    @pytest.mark.parametrize("cell", _NO_DATA_CELLS.values(), ids=_NO_DATA_CELLS.keys())
    def test_unavailable_keeps_the_placeholder_value(self, cell):
        fragment = _widget().render_html(
            ctx_for(*cell, theme="watchos"), WidgetState(entity=_condition_entity("unavailable"))
        )
        assert "--" in fragment
        assert "°" not in fragment

    @pytest.mark.parametrize("cell", _NO_DATA_CELLS.values(), ids=_NO_DATA_CELLS.keys())
    def test_missing_entity_shows_the_placeholder(self, cell):
        fragment = _widget().render_html(ctx_for(*cell, theme="watchos"), WidgetState(entity=None))
        assert SUN not in fragment
        assert all(tint == "var(--muted)" for tint, _ in _icons(fragment))

    @pytest.mark.parametrize(
        "cell", _NO_DATA_FORECAST_CELLS.values(), ids=_NO_DATA_FORECAST_CELLS.keys()
    )
    @pytest.mark.parametrize(
        "day",
        [
            {"condition": "smoky"},
            {"condition": "unavailable"},
            {},  # no condition key at all
        ],
        ids=["unrecognised", "unavailable", "missing"],
    )
    def test_forecast_day_without_a_glyph_is_muted_not_sunny(self, day, cell):
        """Columns, rows and the mini strip all share the no-data fallback."""
        # Two days: a strip of today alone gives way to the hi/lo chips.
        forecast = [
            {"datetime": "2025-12-29T00:00:00+00:00", "condition": "rainy", "temperature": 20},
            {"datetime": "2025-12-30T00:00:00+00:00", "temperature": 20, "templow": 10, **day},
        ]
        state = WidgetState(entity=_condition_entity("rainy", temperature=18), forecast=forecast)
        fragment = _widget().render_html(ctx_for(*cell, theme="watchos"), state)

        icons = _icons(fragment)
        assert SUN not in fragment
        # The hero (rainy) first, then today, then the day under test.
        assert icons[-1] == ("var(--muted)", NO_DATA)

    def test_known_condition_keeps_its_glyph(self):
        fragment = _widget().render_html(
            ctx_for(*_NO_DATA_CELLS["fullscreen"], theme="watchos"),
            WidgetState(entity=_condition_entity("sunny", temperature=24)),
        )
        assert _icons(fragment)[0] == ("var(--warning)", SUN)


# ============================================================================
# Today's weather in small cells: condition, temperature, high and low
# ============================================================================

_SMALL_NOW = datetime(2026, 12, 3, 9, 37, tzinfo=UTC)

_SMALL_FORECAST = [
    {"datetime": f"2026-12-0{day}T00:00:00+00:00", "condition": c, "temperature": hi, "templow": lo}
    for day, c, hi, lo in ((3, "fog", 9.9, 3.8), (4, "rainy", 11, 6), (5, "cloudy", 8, 2))
]

# The two "today" cells the agent tried.
TODAY_NO_FORECAST = {"show_forecast": False, "show_high_low": True, "show_humidity": False}
TODAY_ONE_DAY = {
    "show_forecast": True,
    "forecast_days": 1,
    "show_high_low": True,
    "show_humidity": False,
}

QUADRANT = (113, 113)


def _small_state(*, temperature: float = 4.1, forecast: list[dict] | None = None) -> WidgetState:
    entity = EntityState(
        entity_id="weather.home",
        state="fog",
        attributes={"friendly_name": "Home", "temperature": temperature, "humidity": 93},
    )
    return WidgetState(
        entity=entity,
        forecast=_SMALL_FORECAST if forecast is None else forecast,
        now=_SMALL_NOW,
    )


def _render_small(
    cell: tuple[int, int], options: dict, theme: str = "watchos", **state: Any
) -> str:
    fragment = _widget(**options).render_html(ctx_for(*cell, theme=theme), _small_state(**state))
    return fragment.rsplit("</style>", 1)[-1]  # the markup, not the scoped CSS


def _font_px(fragment: str, marker: str) -> float:
    match = re.search(rf'class="{marker}".*?font-size: ([\d.]+)px', fragment)
    assert match, f"no inline font-size for {marker}"
    return float(match.group(1))


def _chip_texts(fragment: str) -> list[str]:
    return re.findall(r'<span class="chip">([^<]*)</span>', fragment)


def _glyph_count(fragment: str, name: str) -> int:
    """How many times an MDI glyph is drawn (as ``mdi_span`` writes it)."""
    return fragment.count(f"&#x{ord(get_mdi_char(name)):X};")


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
        fragment = _render_small(QUADRANT, TODAY_NO_FORECAST, theme)
        assert "FOG" in fragment
        assert "4°" in fragment
        assert _chip_texts(fragment) == ["10° / 4°"]


class TestNarrowCellsCarryThePair:
    """Cells under 100px wide keep the pair once they are tall enough."""

    @pytest.mark.parametrize(("width", "height"), [(73, 114), (72, 236), (77, 236)])
    def test_tall_narrow_cells_carry_the_pair(self, width, height):
        fragment = _render_small((width, height), TODAY_NO_FORECAST)
        assert _chip_texts(fragment) == ["10° / 4°"]

    @pytest.mark.parametrize(("width", "height"), [(73, 73), (69, 65), (76, 73), (73, 69)])
    def test_3x3_tiles_stay_icon_and_value(self, width, height):
        """A 10px line under a 73px tile's hero would halve the value."""
        fragment = _render_small((width, height), TODAY_NO_FORECAST)
        assert "chip" not in fragment
        assert "4°" in fragment

    @pytest.mark.parametrize("theme", ["watchos", "standby", "brutal"])
    @pytest.mark.parametrize(("width", "height"), [(72, 236), (73, 114), (100, 100), (113, 113)])
    @pytest.mark.parametrize(("high", "low"), [(9.9, 3.8), (-12, -18), (-112, -118), (104, 88)])
    def test_the_pair_never_runs_past_the_cell(self, theme, width, height, high, low):
        """It tightens, then drops: Blitz would draw it over the edge."""
        ctx = ctx_for(width, height, theme=theme)
        forecast = [{**_SMALL_FORECAST[0], "temperature": high, "templow": low}]
        fragment = _render_small((width, height), TODAY_NO_FORECAST, theme, forecast=forecast)
        room = cell_box(ctx)[0] - 1.7 * chip_px(ctx)
        for text in _chip_texts(fragment):
            assert metrics_for(ctx.theme).width(text, chip_px(ctx), "bold") <= room

    def test_wide_readings_tighten_before_they_drop(self):
        ctx = ctx_for(72, 236, theme="watchos")
        assert _fitted_pair(ctx, ["10°", "4°"]) == "10° / 4°"
        assert _fitted_pair(ctx, ["-12°", "-18°"]) == "-12°/-18°"
        assert _fitted_pair(ctx, ["-1112°", "-1118°"]) is None


# Every family a one-day strip reached: quadrants, fullscreen, the corner
# hero, split rows, 3x2 tiles (mini strip) and split columns (rows).
ONE_DAY_CELLS = [QUADRANT, (108, 108), (240, 240), (152, 152), (236, 114), (114, 73), (72, 236)]


class TestOneDayForecastDoesNotRepeatToday:
    """A strip of today alone gives way to today's high/low."""

    @pytest.mark.parametrize(("width", "height"), ONE_DAY_CELLS)
    def test_no_strip_and_one_condition_glyph(self, width, height):
        fragment = _render_small((width, height), TODAY_ONE_DAY)
        assert "wx-strip" not in fragment
        assert "wx-list" not in fragment
        assert "wx-day" not in fragment
        assert _glyph_count(fragment, WEATHER_ICONS["fog"]) == 1

    @pytest.mark.parametrize(("width", "height"), ONE_DAY_CELLS)
    def test_today_high_low_ride_in_the_chips(self, width, height):
        fragment = _render_small((width, height), TODAY_ONE_DAY)
        assert 'class="chips"' in fragment
        chips = fragment.split('class="chips"', 1)[1]  # nothing follows them
        assert "10°" in chips
        assert "4°" in chips

    def test_quadrant_matches_the_no_forecast_cell(self):
        """Both ways of asking for "today" draw the same quadrant."""
        assert _render_small(QUADRANT, TODAY_ONE_DAY) == _render_small(QUADRANT, TODAY_NO_FORECAST)

    def test_a_provider_with_one_day_is_today_too(self):
        """Three days asked, one sent: still only today."""
        fragment = _render_small(QUADRANT, {}, forecast=_SMALL_FORECAST[:1])
        assert "wx-strip" not in fragment
        assert _chip_texts(fragment) == ["10° / 4°"]

    def test_one_day_from_tomorrow_is_a_forecast(self):
        options = {**TODAY_ONE_DAY, "forecast_start_tomorrow": True}
        fragment = _render_small((240, 240), options)
        assert "wx-strip" in fragment
        assert "FRI" in fragment
        assert _glyph_count(fragment, WEATHER_ICONS["rainy"]) == 1

    def test_without_high_low_the_hero_stands_alone(self):
        options = {**TODAY_ONE_DAY, "show_high_low": False}
        fragment = _render_small(QUADRANT, options)
        assert "wx-strip" not in fragment
        assert "chip" not in fragment
        assert "10°" not in fragment


class TestQuadrantHeroArrangement:
    """With a band under it, a quadrant's icon sits beside the value."""

    @pytest.mark.parametrize("theme", ["watchos", "standby"])
    @pytest.mark.parametrize("options", [TODAY_NO_FORECAST, TODAY_ONE_DAY, {}])
    def test_icon_beside_the_value(self, options, theme):
        """Stacked, icon and value split the band and the value lands near 30px."""
        fragment = _render_small(QUADRANT, options, theme)
        assert 'class="wx-main"' in fragment

    @pytest.mark.parametrize("theme", ["watchos", "standby"])
    def test_today_cell_keeps_a_poster_value(self, theme):
        """The pair costs the value next to nothing over a hero-only cell."""
        alone = {"show_forecast": False, "show_high_low": False, "show_humidity": False}
        today = _font_px(_render_small(QUADRANT, TODAY_NO_FORECAST, theme), "t-hero")
        solo = _font_px(_render_small(QUADRANT, alone, theme), "t-hero")
        assert today >= solo * 0.95
        assert today >= 45.0

    @pytest.mark.parametrize(("width", "height"), [(114, 236), (73, 114), (72, 236)])
    def test_tall_narrow_cells_keep_stacking(self, width, height):
        fragment = _render_small((width, height), TODAY_NO_FORECAST)
        assert 'class="wx-main stack"' in fragment

    @pytest.mark.parametrize(("width", "height"), [QUADRANT, (148, 148), (114, 236)])
    def test_the_arrangement_ignores_the_reading(self, width, height):
        """Geometry decides, so a grid's cells all take the same shape."""
        shapes = {
            _render_small((width, height), TODAY_NO_FORECAST, temperature=t).count("wx-main stack")
            for t in (4.1, -12.4, 104.0)
        }
        assert len(shapes) == 1
