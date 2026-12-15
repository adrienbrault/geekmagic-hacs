"""Tests for EntityWidget: inline layout, units, color thresholds, and chart precision."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any, ClassVar

import pytest

from custom_components.geekmagic.cellcheck import text_overflow
from custom_components.geekmagic.htmldoc import build_cell_document
from custom_components.geekmagic.widgets.base import Widget, WidgetConfig
from custom_components.geekmagic.widgets.chart import ChartWidget
from custom_components.geekmagic.widgets.entity import EntityWidget
from custom_components.geekmagic.widgets.gauge import GaugeWidget
from custom_components.geekmagic.widgets.helpers import resolve_threshold_color
from custom_components.geekmagic.widgets.state import EntityState, WidgetState
from custom_components.geekmagic.widgets.theme import THEME_CLASSIC, THEME_WATCHOS

from .conftest import ctx_for

# ============================================================================
# EntityWidget single-row inline layout (GitHub issue #194)
# ============================================================================


def _inline_entity(
    entity_id: str = "sensor.living_temp",
    state: str = "22.5",
    *,
    friendly_name: str = "Living Room",
    unit: str | None = "°C",
    device_class: str | None = "temperature",
    icon: str | None = None,
) -> EntityState:
    attrs: dict[str, object] = {"friendly_name": friendly_name}
    if unit is not None:
        attrs["unit_of_measurement"] = unit
    if device_class is not None:
        attrs["device_class"] = device_class
    if icon is not None:
        attrs["icon"] = icon
    return EntityState(entity_id=entity_id, state=state, attributes=attrs)


def _hero_px(fragment: str) -> float:
    """Extract the fitted hero font-size in px from a rendered fragment."""
    hero_part = fragment.split('class="t-hero"', 1)[1]
    match = re.search(r"font-size:\s*([\d.]+)px", hero_part)
    assert match is not None, f"no hero font-size found in {hero_part!r}"
    return float(match.group(1))


class TestEntityLayoutOption:
    """Schema and option handling for EntityWidget.layout."""

    def test_schema_exposes_layout_select(self) -> None:
        opts = {opt["key"]: opt for opt in EntityWidget.SCHEMA["options"]}
        assert "layout" in opts
        assert opts["layout"]["type"] == "select"
        assert opts["layout"]["options"] == ["stacked", "inline"]
        assert opts["layout"]["default"] == "stacked"

    def test_default_layout_is_stacked(self) -> None:
        widget = EntityWidget(WidgetConfig(widget_type="entity", slot=0, entity_id="sensor.temp"))
        assert widget.layout == "stacked"

    def test_unknown_layout_falls_back_to_stacked(self) -> None:
        widget = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.temp",
                options={"layout": "diagonal"},
            )
        )
        assert widget.layout == "stacked"

    def test_stacked_explicit_matches_default_byte_for_byte(self) -> None:
        ctx = ctx_for(228, 72, theme=THEME_WATCHOS)
        state = WidgetState(entity=_inline_entity())
        default_w = EntityWidget(
            WidgetConfig(widget_type="entity", slot=0, entity_id="sensor.living_temp")
        )
        stacked_w = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.living_temp",
                options={"layout": "stacked"},
            )
        )
        assert default_w.render_html(ctx, state) == stacked_w.render_html(ctx, state)


class TestEntityInlineRendering:
    """Rendering behaviour of EntityWidget in inline mode."""

    WIDE_SHORT = ctx_for(228, 72, theme=THEME_WATCHOS)

    def test_inline_renders_horizontal_row_with_icon_label_and_value(self) -> None:
        widget = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.living_temp",
                label="Temp",
                options={"layout": "inline"},
            )
        )
        frag = widget.render_html(self.WIDE_SHORT, WidgetState(entity=_inline_entity()))
        assert 'class="cell row"' in frag
        assert "justify-content: space-between" in frag
        assert "align-items: center" in frag
        assert 'class="icon"' in frag
        assert "TEMP" in frag
        assert ">22.5<" in frag
        assert ">°C</span>" in frag

    def test_inline_value_is_larger_than_stacked_in_short_wide_cell(self) -> None:
        state = WidgetState(entity=_inline_entity(friendly_name="Temp"))
        stacked = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.living_temp",
                options={"layout": "stacked"},
            )
        )
        inline = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.living_temp",
                options={"layout": "inline"},
            )
        )
        stacked_px = _hero_px(stacked.render_html(self.WIDE_SHORT, state))
        inline_px = _hero_px(inline.render_html(self.WIDE_SHORT, state))
        assert inline_px > stacked_px

    def test_inline_icon_only_hides_label_and_grows_value(self) -> None:
        state = WidgetState(entity=_inline_entity(friendly_name="Temp"))
        with_label = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.living_temp",
                options={"layout": "inline", "show_name": True},
            )
        )
        icon_only = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.living_temp",
                options={"layout": "inline", "show_name": False},
            )
        )
        frag = icon_only.render_html(self.WIDE_SHORT, state)
        assert 'class="icon"' in frag
        assert 'class="t-label"' not in frag
        assert "justify-content: space-between" in frag
        assert _hero_px(frag) > _hero_px(with_label.render_html(self.WIDE_SHORT, state))

    def test_inline_label_only_omits_icon(self) -> None:
        widget = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.living_temp",
                label="Temp",
                options={"layout": "inline", "show_icon": False},
            )
        )
        frag = widget.render_html(self.WIDE_SHORT, WidgetState(entity=_inline_entity()))
        assert 'class="icon"' not in frag
        assert "TEMP" in frag
        assert "justify-content: space-between" in frag

    def test_inline_value_only_centers_hero(self) -> None:
        widget = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.living_temp",
                options={"layout": "inline", "show_icon": False, "show_name": False},
            )
        )
        frag = widget.render_html(self.WIDE_SHORT, WidgetState(entity=_inline_entity()))
        assert 'class="icon"' not in frag
        assert 'class="t-label"' not in frag
        assert "justify-content: center" in frag
        assert ">22.5<" in frag

    def test_inline_absent_entity_dims_placeholder_and_mutes_icon(self) -> None:
        widget = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.living_temp",
                label="Temp",
                options={"layout": "inline", "icon": "thermometer"},
            )
        )
        frag = widget.render_html(self.WIDE_SHORT, WidgetState(entity=None))
        assert "--" in frag
        assert "var(--text-tertiary)" in frag
        assert "var(--muted)" in frag

    def test_inline_muted_state_tints_icon_unless_custom_color(self) -> None:
        entity = _inline_entity(
            "binary_sensor.door",
            "off",
            friendly_name="Door",
            unit=None,
            device_class="door",
        )
        default_w = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="binary_sensor.door",
                options={"layout": "inline"},
            )
        )
        colored_w = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="binary_sensor.door",
                color=(10, 200, 100),
                options={"layout": "inline"},
            )
        )
        assert "var(--muted)" in default_w.render_html(self.WIDE_SHORT, WidgetState(entity=entity))
        colored_frag = colored_w.render_html(self.WIDE_SHORT, WidgetState(entity=entity))
        assert "rgb(10, 200, 100)" in colored_frag
        assert "var(--muted)" not in colored_frag

    def test_inline_hero_hint_and_sibling_cap(self) -> None:
        num_w = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.living_temp",
                options={"layout": "inline"},
            )
        )
        word_w = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="binary_sensor.door",
                options={"layout": "inline"},
            )
        )
        num_hint = num_w.hero_hint(self.WIDE_SHORT, WidgetState(entity=_inline_entity()))
        assert num_hint is not None
        assert num_hint[0] == "inline_num"
        assert num_hint[1] > 20.0

        door = _inline_entity(
            "binary_sensor.door", "on", friendly_name="Door", unit=None, device_class="door"
        )
        word_hint = word_w.hero_hint(self.WIDE_SHORT, WidgetState(entity=door))
        assert word_hint is not None
        assert word_hint[0] == "inline_word"

        assert num_w.hero_hint(self.WIDE_SHORT, WidgetState(entity=None)) is None

        capped_ctx = ctx_for(228, 72, theme=THEME_WATCHOS, extra={"hero_px_cap": 28.0})
        frag = num_w.render_html(capped_ctx, WidgetState(entity=_inline_entity()))
        assert _hero_px(frag) <= 28.0


class TestEntityInlineNoOverflow:
    """Verify inline EntityWidget never overflows cell bounds via cellcheck."""

    @pytest.mark.parametrize(
        "size",
        [
            (228, 72),  # three_row
            (228, 111),  # split_vertical
            (111, 72),  # grid_3x2
            (111, 111),  # grid_2x2
            (72, 72),  # grid_3x3
            (240, 240),  # fullscreen
        ],
    )
    @pytest.mark.parametrize("theme", [THEME_WATCHOS, THEME_CLASSIC], ids=["watchos", "classic"])
    @pytest.mark.parametrize(
        "case",
        [
            ({"layout": "inline"}, "Living Room Temperature", "22.5", "°C"),
            ({"layout": "inline", "show_name": False}, "Living Room", "1234.5", "kWh"),
            ({"layout": "inline", "show_icon": False}, "CO2 Level", "1420", "ppm"),
            ({"layout": "inline", "show_icon": False, "show_name": False}, "Temp", "99.9", "%"),
        ],
    )
    def test_no_text_overflow(
        self,
        size: tuple[int, int],
        theme,
        case: tuple[dict[str, object], str, str, str],
    ) -> None:
        options, label, value, unit = case
        w, h = size
        ctx = ctx_for(w, h, theme=theme)
        widget = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.probe",
                label=label,
                options=options,
            )
        )
        entity = _inline_entity("sensor.probe", value, friendly_name=label, unit=unit)
        frag = widget.render_html(ctx, WidgetState(entity=entity))
        doc = build_cell_document(frag, theme)
        assert text_overflow(doc, w, h) == [], f"overflow at {size} ({theme.name}): {options}"


# ============================================================================
# Narrow-cell 3-char units, EntityWidget color thresholds, ChartWidget precision
# ============================================================================

NOW = datetime(2026, 5, 4, 9, 30, tzinfo=UTC)
CELL_2X2 = ctx_for(115, 115)
CELL_3X3 = ctx_for(76, 76)
CELL_FULL = ctx_for(224, 224)


def _metric_entity(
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


def _metric_state(entity: EntityState | None, history: list[float] | None = None) -> WidgetState:
    return WidgetState(entity=entity, history=history or [], now=NOW)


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


class TestEntityNarrowCellUnits:
    @pytest.mark.parametrize("unit", ["°C", "%", "W", "kWh", "kVA", "rpm", "hPa"])
    def test_narrow_3x3_cell_keeps_up_to_3_char_units(self, unit: str) -> None:
        widget = EntityWidget(
            WidgetConfig(widget_type="entity", slot=0, entity_id="sensor.energy", label="Power")
        )
        fragment = widget.render_html(CELL_3X3, _metric_state(_metric_entity("72.9", unit=unit)))
        assert f">{unit}</span>" in fragment

    @pytest.mark.parametrize("unit", ["km/h", "L/min", "µg/m³", "mbar"])
    def test_narrow_3x3_cell_drops_units_over_3_chars(self, unit: str) -> None:
        widget = EntityWidget(
            WidgetConfig(widget_type="entity", slot=0, entity_id="sensor.speed", label="Speed")
        )
        fragment = widget.render_html(CELL_3X3, _metric_state(_metric_entity("42", unit=unit)))
        assert unit not in fragment

    def test_wide_cell_keeps_long_units(self) -> None:
        widget = EntityWidget(
            WidgetConfig(widget_type="entity", slot=0, entity_id="sensor.speed", label="Speed")
        )
        fragment = widget.render_html(CELL_2X2, _metric_state(_metric_entity("42", unit="km/h")))
        assert ">km/h</span>" in fragment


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
        entity = _metric_entity(state, entity_id="sensor.temp", unit="°C", icon="mdi:thermometer")
        fragment = widget.render_html(CELL_2X2, _metric_state(entity))
        assert f'class="t-hero" style="color: {expected_rgb}"' in fragment
        assert f"color: {expected_rgb}" in fragment
        # Threshold color applies even for state "0" instead of muting it.
        assert "var(--muted)" not in fragment

    def test_below_all_thresholds_falls_back_to_theme_default(self) -> None:
        widget = self._widget(color_thresholds=self.THRESHOLDS)
        entity = _metric_entity("-5", entity_id="sensor.temp", unit="°C", icon="mdi:thermometer")
        fragment = widget.render_html(CELL_2X2, _metric_state(entity))
        assert 'class="t-hero">' in fragment
        assert "rgb(50, 215, 75)" not in fragment

    @pytest.mark.parametrize("absent_state", ["unavailable", "unknown", ""])
    def test_absent_state_does_not_trigger_threshold(self, absent_state: str) -> None:
        widget = self._widget(color_thresholds=self.THRESHOLDS)
        entity = _metric_entity(absent_state, entity_id="sensor.temp", icon="mdi:thermometer")
        fragment = widget.render_html(CELL_2X2, _metric_state(entity))
        assert 'class="t-hero" style="color: var(--text-tertiary)"' in fragment
        assert "rgb(50, 215, 75)" not in fragment

    def test_missing_entity_does_not_trigger_threshold(self) -> None:
        widget = self._widget(color_thresholds=self.THRESHOLDS)
        fragment = widget.render_html(CELL_2X2, _metric_state(None))
        assert 'class="t-hero" style="color: var(--text-tertiary)"' in fragment
        assert "rgb(50, 215, 75)" not in fragment

    def test_non_numeric_state_ignores_thresholds(self) -> None:
        widget = self._widget(color_thresholds=self.THRESHOLDS)
        entity = _metric_entity("home", entity_id="person.alice")
        fragment = widget.render_html(CELL_2X2, _metric_state(entity))
        assert 'class="t-hero">' in fragment
        assert "rgb(50, 215, 75)" not in fragment

    def test_attribute_value_evaluates_thresholds(self) -> None:
        widget = self._widget(attribute="load", color_thresholds=self.THRESHOLDS)
        entity = _metric_entity("on", entity_id="sensor.temp", load=62.5)
        fragment = widget.render_html(CELL_2X2, _metric_state(entity))
        assert 'class="t-hero" style="color: rgb(255, 69, 58)"' in fragment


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
        entity = _metric_entity("23.456", entity_id="sensor.temp", unit="°C")
        fragment = self._chart().render_html(CELL_FULL, _metric_state(entity, [95.4, 125.67]))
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
        entity = _metric_entity("23.456", entity_id="sensor.temp", unit="°C")
        fragment = self._chart(precision=precision).render_html(
            CELL_FULL, _metric_state(entity, self.HISTORY)
        )
        assert self._header_value(fragment) == expected_val
        assert self._footer_bound_values(fragment) == [expected_lo, expected_hi]

    def test_precision_applies_to_large_range_bounds(self) -> None:
        entity = _metric_entity("123.456", entity_id="sensor.power", unit="W")
        fragment = self._chart(precision=2).render_html(
            CELL_FULL, _metric_state(entity, [100.123, 250.789])
        )
        assert self._header_value(fragment) == "123.46"
        assert self._footer_bound_values(fragment) == ["100.12", "250.79"]

    def test_footer_shows_unit_when_room_and_drops_when_tight(self) -> None:
        entity = _metric_entity("0.432", entity_id="sensor.price", unit="£")
        wide = self._chart(precision=3).render_html(
            ctx_for(228, 111),
            _metric_state(entity, [0.412, 0.458]),
        )
        # Unit appears twice in footer (L and H) plus once in header
        assert wide.count(">£</span>") == 3

        long_unit = _metric_entity("123.45", entity_id="sensor.solar", unit="kWh/m²")
        tight = self._chart(precision=2).render_html(
            ctx_for(111, 111),
            _metric_state(long_unit, [100.12, 250.79]),
        )
        # Header has the unit once, footer drops it when tight
        assert tight.count(">kWh/m²</span>") == 1

    def test_precision_formats_compact_tile_value(self) -> None:
        entity = _metric_entity("23.456", entity_id="sensor.temp", unit="°C")
        fragment = self._chart(precision=0).render_html(
            CELL_3X3, _metric_state(entity, self.HISTORY)
        )
        assert ">23°C</div>" in fragment

    @pytest.mark.parametrize(
        ("state", "precision", "expected"),
        [("-0.04", 1, "0.0"), ("-0.4", 0, "0")],
    )
    def test_rounded_negative_zero_drops_sign(
        self, state: str, precision: int, expected: str
    ) -> None:
        entity = _metric_entity(state, entity_id="sensor.temp", unit="°C")
        fragment = self._chart(precision=precision).render_html(
            CELL_FULL, _metric_state(entity, [-0.04, 1.0])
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
        entity = _metric_entity("23.456", entity_id="sensor.temp", unit="°C")
        fragment = self._chart(precision=precision).render_html(
            CELL_FULL, _metric_state(entity, self.HISTORY)
        )
        assert self._header_value(fragment) == expected
