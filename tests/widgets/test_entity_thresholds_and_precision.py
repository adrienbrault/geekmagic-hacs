"""Tests for narrow-cell 3-char units, EntityWidget color thresholds, and ChartWidget precision.

Covers GitHub issues #325 and #219:
- EntityWidget keeps 3-char units (kWh, kVA, rpm) in narrow cells while still
  dropping longer units (km/h, L/min).
- EntityWidget supports ``color_thresholds`` (same schema & semantics as GaugeWidget).
- ChartWidget supports ``precision`` for both current-value and min/max range labels.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any, ClassVar

import pytest

from custom_components.geekmagic.htmldoc import CellContext
from custom_components.geekmagic.widgets.base import Widget, WidgetConfig
from custom_components.geekmagic.widgets.chart import ChartWidget
from custom_components.geekmagic.widgets.entity import EntityWidget
from custom_components.geekmagic.widgets.gauge import GaugeWidget
from custom_components.geekmagic.widgets.helpers import resolve_threshold_color
from custom_components.geekmagic.widgets.state import EntityState, WidgetState
from custom_components.geekmagic.widgets.theme import DEFAULT_THEME

NOW = datetime(2026, 5, 4, 9, 30, tzinfo=UTC)
CELL_2X2 = CellContext(width=115, height=115, slot_index=0, theme=DEFAULT_THEME)
CELL_3X3 = CellContext(width=76, height=76, slot_index=0, theme=DEFAULT_THEME)
CELL_FULL = CellContext(width=224, height=224, slot_index=0, theme=DEFAULT_THEME)


def _entity(
    state: str,
    *,
    entity_id: str = "sensor.energy",
    unit: str | None = None,
    **attributes: Any,
) -> EntityState:
    attrs: dict[str, Any] = {"friendly_name": "Energy", **attributes}
    if unit is not None:
        attrs["unit_of_measurement"] = unit
    return EntityState(entity_id=entity_id, state=state, attributes=attrs)


def _state(entity: EntityState | None, history: list[float] | None = None) -> WidgetState:
    return WidgetState(entity=entity, history=history or [], now=NOW)


# ---------------------------------------------------------------------------
# resolve_threshold_color
# ---------------------------------------------------------------------------


class TestResolveThresholdColor:
    def test_picks_highest_matching_threshold(self) -> None:
        thresholds = [
            {"value": 50, "color": [255, 69, 58]},
            {"value": 0, "color": [50, 215, 75]},
            {"value": 25, "color": [255, 159, 10]},
        ]
        assert resolve_threshold_color(-1.0, thresholds) is None
        assert resolve_threshold_color(0.0, thresholds) == (50, 215, 75)
        assert resolve_threshold_color(24.9, thresholds) == (50, 215, 75)
        assert resolve_threshold_color(25.0, thresholds) == (255, 159, 10)
        assert resolve_threshold_color(80.0, thresholds) == (255, 69, 58)

    def test_clamps_rgb_and_skips_malformed_entries(self) -> None:
        thresholds: list[Any] = [
            "not-a-dict",
            {"value": "nan", "color": [1, 2, 3]},
            {"value": 10, "color": [1, 2]},
            {"value": 10, "color": ["bad", 0, 0]},
            {"value": 10, "color": [300, -5, 128]},
        ]
        assert resolve_threshold_color(15.0, thresholds) == (255, 0, 128)

    def test_empty_or_none_returns_none(self) -> None:
        assert resolve_threshold_color(42.0, []) is None
        assert resolve_threshold_color(42.0, None) is None


# ---------------------------------------------------------------------------
# EntityWidget: narrow-cell 3-char units (#325)
# ---------------------------------------------------------------------------


class TestEntityNarrowCellUnits:
    @pytest.mark.parametrize("unit", ["°C", "%", "W", "kWh", "kVA", "rpm", "hPa"])
    def test_narrow_3x3_cell_keeps_up_to_3_char_units(self, unit: str) -> None:
        widget = EntityWidget(
            WidgetConfig(widget_type="entity", slot=0, entity_id="sensor.energy", label="Power")
        )
        fragment = widget.render_html(CELL_3X3, _state(_entity("72.9", unit=unit)))
        assert f">{unit}</span>" in fragment

    @pytest.mark.parametrize("unit", ["km/h", "L/min", "µg/m³", "mbar"])
    def test_narrow_3x3_cell_drops_units_over_3_chars(self, unit: str) -> None:
        widget = EntityWidget(
            WidgetConfig(widget_type="entity", slot=0, entity_id="sensor.speed", label="Speed")
        )
        fragment = widget.render_html(CELL_3X3, _state(_entity("42", unit=unit)))
        assert unit not in fragment

    def test_wide_cell_keeps_long_units(self) -> None:
        widget = EntityWidget(
            WidgetConfig(widget_type="entity", slot=0, entity_id="sensor.speed", label="Speed")
        )
        fragment = widget.render_html(CELL_2X2, _state(_entity("42", unit="km/h")))
        assert ">km/h</span>" in fragment


# ---------------------------------------------------------------------------
# EntityWidget: color_thresholds (#325, #219)
# ---------------------------------------------------------------------------


class TestEntityColorThresholds:
    THRESHOLDS: ClassVar[list[dict[str, Any]]] = [
        {"value": 0, "color": [50, 215, 75]},
        {"value": 25, "color": [255, 159, 10]},
        {"value": 50, "color": [255, 69, 58]},
    ]

    def _widget(self, **options: Any) -> EntityWidget:
        return EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.temp",
                label="Temp",
                options=options,
            )
        )

    def test_schema_matches_gauge_widget(self) -> None:
        def option(cls: type[Widget]) -> dict[str, Any]:
            return next(o for o in cls.SCHEMA["options"] if o["key"] == "color_thresholds")

        assert option(EntityWidget) == option(GaugeWidget)

    @pytest.mark.parametrize(
        ("state", "expected_rgb"),
        [
            ("0", "rgb(50, 215, 75)"),
            ("22.5", "rgb(50, 215, 75)"),
            ("25", "rgb(255, 159, 10)"),
            ("49.9", "rgb(255, 159, 10)"),
            ("50", "rgb(255, 69, 58)"),
            ("85", "rgb(255, 69, 58)"),
        ],
    )
    def test_threshold_colors_hero_and_icon(self, state: str, expected_rgb: str) -> None:
        widget = self._widget(color_thresholds=self.THRESHOLDS)
        entity = _entity(state, entity_id="sensor.temp", unit="°C", icon="mdi:thermometer")
        fragment = widget.render_html(CELL_2X2, _state(entity))
        assert f'class="t-hero" style="color: {expected_rgb}"' in fragment
        assert f"color: {expected_rgb}" in fragment
        # Threshold color applies even for state "0" instead of muting it.
        assert "var(--muted)" not in fragment

    def test_below_all_thresholds_falls_back_to_theme_default(self) -> None:
        widget = self._widget(color_thresholds=self.THRESHOLDS)
        entity = _entity("-5", entity_id="sensor.temp", unit="°C", icon="mdi:thermometer")
        fragment = widget.render_html(CELL_2X2, _state(entity))
        assert 'class="t-hero">' in fragment
        assert "rgb(50, 215, 75)" not in fragment

    @pytest.mark.parametrize("absent_state", ["unavailable", "unknown", ""])
    def test_absent_state_does_not_trigger_threshold(self, absent_state: str) -> None:
        widget = self._widget(color_thresholds=self.THRESHOLDS)
        entity = _entity(absent_state, entity_id="sensor.temp", icon="mdi:thermometer")
        fragment = widget.render_html(CELL_2X2, _state(entity))
        assert 'class="t-hero" style="color: var(--text-tertiary)"' in fragment
        assert "rgb(50, 215, 75)" not in fragment

    def test_missing_entity_does_not_trigger_threshold(self) -> None:
        widget = self._widget(color_thresholds=self.THRESHOLDS)
        fragment = widget.render_html(CELL_2X2, _state(None))
        assert 'class="t-hero" style="color: var(--text-tertiary)"' in fragment
        assert "rgb(50, 215, 75)" not in fragment

    def test_non_numeric_state_ignores_thresholds(self) -> None:
        widget = self._widget(color_thresholds=self.THRESHOLDS)
        entity = _entity("home", entity_id="person.alice")
        fragment = widget.render_html(CELL_2X2, _state(entity))
        assert 'class="t-hero">' in fragment
        assert "rgb(50, 215, 75)" not in fragment

    def test_attribute_value_evaluates_thresholds(self) -> None:
        widget = self._widget(attribute="load", color_thresholds=self.THRESHOLDS)
        entity = _entity("on", entity_id="sensor.temp", load=62.5)
        fragment = widget.render_html(CELL_2X2, _state(entity))
        assert 'class="t-hero" style="color: rgb(255, 69, 58)"' in fragment


# ---------------------------------------------------------------------------
# ChartWidget: precision (#219)
# ---------------------------------------------------------------------------


class TestChartPrecision:
    HISTORY: ClassVar[list[float]] = [18.234, 21.567, 24.789]

    def _chart(self, **options: Any) -> ChartWidget:
        return ChartWidget(
            WidgetConfig(
                widget_type="chart",
                slot=0,
                entity_id="sensor.temp",
                label="Temp",
                options=options,
            )
        )

    @staticmethod
    def _header_value(fragment: str) -> str:
        match = re.search(r'class="t-value"[^>]*>([^<]+)', fragment)
        assert match, fragment
        return match.group(1)

    @staticmethod
    def _footer_bound_values(fragment: str) -> list[str]:
        return re.findall(r"color: var\(--text-secondary\)[^>]*>([^<]+)", fragment)

    def test_precision_schema_matches_entity_and_gauge(self) -> None:
        def option(cls: type[Widget]) -> dict[str, Any]:
            return next(o for o in cls.SCHEMA["options"] if o["key"] == "precision")

        assert option(ChartWidget) == option(EntityWidget)
        assert option(ChartWidget) == option(GaugeWidget)

    def test_default_preserves_existing_formatting(self) -> None:
        entity = _entity("23.456", entity_id="sensor.temp", unit="°C")
        fragment = self._chart().render_html(CELL_FULL, _state(entity, [95.4, 125.67]))
        assert self._header_value(fragment) == "23.5"
        assert self._footer_bound_values(fragment) == ["95.4", "126"]

    @pytest.mark.parametrize(
        ("precision", "expected_val", "expected_lo", "expected_hi"),
        [
            (0, "23", "18", "25"),
            (1, "23.5", "18.2", "24.8"),
            (2, "23.46", "18.23", "24.79"),
            (3, "23.456", "18.234", "24.789"),
        ],
    )
    def test_precision_formats_value_and_bounds(
        self,
        precision: int,
        expected_val: str,
        expected_lo: str,
        expected_hi: str,
    ) -> None:
        entity = _entity("23.456", entity_id="sensor.temp", unit="°C")
        fragment = self._chart(precision=precision).render_html(
            CELL_FULL, _state(entity, self.HISTORY)
        )
        assert self._header_value(fragment) == expected_val
        assert self._footer_bound_values(fragment) == [expected_lo, expected_hi]

    def test_precision_applies_to_large_range_bounds(self) -> None:
        entity = _entity("123.456", entity_id="sensor.power", unit="W")
        fragment = self._chart(precision=2).render_html(
            CELL_FULL, _state(entity, [100.123, 250.789])
        )
        assert self._header_value(fragment) == "123.46"
        assert self._footer_bound_values(fragment) == ["100.12", "250.79"]

    def test_footer_shows_unit_when_room_and_drops_when_tight(self) -> None:
        entity = _entity("0.432", entity_id="sensor.price", unit="£")
        wide = self._chart(precision=3).render_html(
            CellContext(width=228, height=111),
            _state(entity, [0.412, 0.458]),
        )
        # Unit appears twice in footer (L and H) plus once in header
        assert wide.count(">£</span>") == 3

        long_unit = _entity("123.45", entity_id="sensor.solar", unit="kWh/m²")
        tight = self._chart(precision=2).render_html(
            CellContext(width=111, height=111),
            _state(long_unit, [100.12, 250.79]),
        )
        # Header has the unit once, footer drops it when tight
        assert tight.count(">kWh/m²</span>") == 1

    def test_precision_formats_compact_tile_value(self) -> None:
        entity = _entity("23.456", entity_id="sensor.temp", unit="°C")
        fragment = self._chart(precision=0).render_html(CELL_3X3, _state(entity, self.HISTORY))
        assert ">23°C</div>" in fragment

    @pytest.mark.parametrize(
        ("state", "precision", "expected"),
        [("-0.04", 1, "0.0"), ("-0.4", 0, "0")],
    )
    def test_rounded_negative_zero_drops_sign(
        self, state: str, precision: int, expected: str
    ) -> None:
        entity = _entity(state, entity_id="sensor.temp", unit="°C")
        fragment = self._chart(precision=precision).render_html(
            CELL_FULL, _state(entity, [-0.04, 1.0])
        )
        assert self._header_value(fragment) == expected
        assert self._footer_bound_values(fragment)[0] == expected

    @pytest.mark.parametrize(
        ("precision", "expected"),
        [
            (None, "23.5"),
            ("", "23.5"),
            ("abc", "23.5"),
            (True, "23.5"),
            (1.7, "23.5"),
            (9, "23.45600"),
            (-1, "23"),
        ],
    )
    def test_malformed_precision_never_breaks_render(self, precision: Any, expected: str) -> None:
        entity = _entity("23.456", entity_id="sensor.temp", unit="°C")
        fragment = self._chart(precision=precision).render_html(
            CELL_FULL, _state(entity, self.HISTORY)
        )
        assert self._header_value(fragment) == expected
