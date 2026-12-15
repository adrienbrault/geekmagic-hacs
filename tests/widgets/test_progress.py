"""Tests for ProgressWidget and MultiProgressWidget: clamping and absent readings."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

import pytest

from custom_components.geekmagic.widgets.base import WidgetConfig
from custom_components.geekmagic.widgets.progress import MultiProgressWidget, ProgressWidget
from custom_components.geekmagic.widgets.state import EntityState, WidgetState

from .conftest import ctx_for

NOW = datetime(2026, 10, 15, 12, 0, tzinfo=UTC)
# A cell where every band (label, raw value, percent) survives.
CELL = ctx_for()

# The bar's fill: ``width: <share>%; height: 100%; background: <colour>``.
_FILL_WIDTH = re.compile(r"width: (-?[\d.]+)%; height: 100%; background")
# The single progress widget's percent hero: ``<span class="t-hero">73</span>``.
_HERO = re.compile(r'<span class="t-hero"[^>]*>(-?[\d.]+)</span>')
# A multi-progress row's percent readout: ``text-align: right">73%</span>``.
_ROW_PERCENT_NUM = re.compile(r'text-align: right">(-?\d+)%</span>')
# A row's percent readout, in its fixed-width column (numeric or "--").
_ROW_PERCENT = re.compile(r'text-align: right">([^<]*)</span>')
# A row's raw "amount/target unit" text.
_ROW_VALUE = re.compile(r'color: var\(--text-secondary\)">([^<]*)</span>')

# States that carry no number, plus the non-finite ones ``float()`` accepts.
ABSENT = ("unavailable", "unknown", "", "NaN", "inf", "-inf")


def _multi(items: list[dict[str, Any]]) -> MultiProgressWidget:
    return MultiProgressWidget(
        WidgetConfig(
            widget_type="multi_progress",
            slot=0,
            entity_id=None,
            options={"items": items},
        )
    )


# ============================================================================
# Negative progress clamping
# ============================================================================


def _neg_state(entity_id: str, value: str) -> WidgetState:
    entity = EntityState(
        entity_id=entity_id,
        state=value,
        attributes={"friendly_name": entity_id.rsplit(".", maxsplit=1)[-1].title()},
    )
    return WidgetState(entity=entity, now=NOW)


def _progress(value: str, **options: Any) -> ProgressWidget:
    return ProgressWidget(
        WidgetConfig(
            widget_type="progress",
            slot=0,
            entity_id="sensor.steps",
            options={"target": 100, **options},
        )
    )


class TestProgressNegativeClamping:
    """A negative progress value fills nothing, not the whole bar."""

    @pytest.mark.parametrize(
        ("value", "share"),
        [
            ("50", "50.0"),
            ("-20", "0.0"),
            ("-0.4", "0.0"),
            ("0", "0.0"),
            ("150", "100.0"),
        ],
    )
    def test_bar_share_never_goes_below_zero(self, value: str, share: str) -> None:
        """The fill is a valid 0..100 CSS width for any reading."""
        fragment = _progress(value).render_html(CELL, _neg_state("sensor.steps", value))
        widths = _FILL_WIDTH.findall(fragment)
        assert widths == [share], fragment

    @pytest.mark.parametrize("value", ["-20", "-0.4"])
    def test_negative_reading_never_shows_a_negative_percent(self, value: str) -> None:
        """The hero agrees with the bar, and the raw reading is still shown."""
        fragment = _progress(value).render_html(CELL, _neg_state("sensor.steps", value))
        assert _HERO.findall(fragment) == ["0"], fragment
        # The chip keeps the real reading, so nothing is hidden from the user.
        assert value in fragment

    def test_hero_hint_sizes_the_clamped_percent(self) -> None:
        """Sibling harmony measures the same string the hero draws."""
        widget = _progress("-20")
        hint = widget.hero_hint(CELL, _neg_state("sensor.steps", "-20"))
        assert hint is not None
        assert hint == _progress("0").hero_hint(CELL, _neg_state("sensor.steps", "0"))

    @pytest.mark.parametrize(
        ("value", "expected"),
        [("50", "50"), ("-20", "0"), ("-0.4", "0"), ("150", "100")],
    )
    def test_multi_progress_rows_are_clamped_too(self, value: str, expected: str) -> None:
        """One row below the scale must not paint a full bar either."""
        widget = _multi([{"entity_id": "sensor.steps", "target": 100}])
        fragment = widget.render_html(CELL, _neg_state("sensor.steps", value))
        assert _ROW_PERCENT_NUM.findall(fragment) == [expected], fragment
        assert all(float(width) >= 0.0 for width in _FILL_WIDTH.findall(fragment)), fragment

    def test_multi_progress_bar_share_matches_the_row_percent(self) -> None:
        """The bar and its own readout never disagree."""
        widget = _multi([{"entity_id": "sensor.steps", "target": 100}])
        fragment = widget.render_html(CELL, _neg_state("sensor.steps", "-20"))
        assert _FILL_WIDTH.findall(fragment) == ["0.0"], fragment

    @pytest.mark.parametrize("target", [0, -50])
    def test_a_useless_target_still_draws_an_empty_bar(self, target: Any) -> None:
        """A zero or negative target has no share to draw."""
        widget = _multi([{"entity_id": "sensor.steps", "target": target}])
        fragment = widget.render_html(CELL, _neg_state("sensor.steps", "20"))
        assert _ROW_PERCENT_NUM.findall(fragment) == ["0"], fragment


# ============================================================================
# Multi-progress absent readings
# ============================================================================


def _steps_entity(state: str, **attributes: Any) -> EntityState:
    return EntityState(
        entity_id="sensor.steps",
        state=state,
        attributes={
            "friendly_name": "Steps",
            "unit_of_measurement": "steps",
            **attributes,
        },
    )


def _row_state(entity: EntityState | None) -> WidgetState:
    return WidgetState(entity=entity, now=NOW)


def _row(**item: Any) -> MultiProgressWidget:
    return _multi([{"entity_id": "sensor.steps", "target": 100, **item}])


class TestMultiProgressAbsentReading:
    """A multi-progress row for a sensor with no reading draws no number."""

    @pytest.mark.parametrize("state", ABSENT)
    def test_percent_column_shows_the_placeholder(self, state: str) -> None:
        """No reading means no percentage — not 0 % of the way to the target."""
        fragment = _row().render_html(CELL, _row_state(_steps_entity(state)))
        assert _ROW_PERCENT.findall(fragment) == ["--"], fragment

    @pytest.mark.parametrize("state", ABSENT)
    def test_raw_value_is_the_placeholder_without_a_target(self, state: str) -> None:
        """The row's "amount/target" slot drops the target it knows nothing about."""
        fragment = _row().render_html(CELL, _row_state(_steps_entity(state)))
        assert _ROW_VALUE.findall(fragment) == ["--"], fragment

    @pytest.mark.parametrize("state", ABSENT)
    def test_bar_draws_no_progress(self, state: str) -> None:
        """The fill is a valid 0 % width, never a full bar from a dead sensor."""
        fragment = _row().render_html(CELL, _row_state(_steps_entity(state)))
        assert _FILL_WIDTH.findall(fragment) == ["0.0"], fragment

    @pytest.mark.parametrize("state", ABSENT)
    def test_the_unit_does_not_ride_the_placeholder(self, state: str) -> None:
        """ "-- steps" would name a unit for a value there is none of.

        The unit is lowercase and the row's label is upper-cased, so a bare
        ``steps`` in the fragment can only be the unit.
        """
        fragment = _row().render_html(CELL, _row_state(_steps_entity(state)))
        assert "steps" not in fragment, fragment

    def test_a_real_zero_is_still_a_reading(self) -> None:
        """A sensor that reports 0 has counted nothing — that is a measurement."""
        fragment = _row().render_html(CELL, _row_state(_steps_entity("0")))
        assert _ROW_VALUE.findall(fragment) == ["0/100 steps"], fragment
        assert _ROW_PERCENT.findall(fragment) == ["0%"], fragment

    def test_a_reading_that_is_present_still_reads(self) -> None:
        fragment = _row().render_html(CELL, _row_state(_steps_entity("42")))
        assert _ROW_VALUE.findall(fragment) == ["42/100 steps"], fragment
        assert _ROW_PERCENT.findall(fragment) == ["42%"], fragment

    def test_a_row_with_no_entity_is_a_bar_nothing_counted_toward(self) -> None:
        """An unconfigured row is not a dead sensor: 0 of its target is the truth."""
        fragment = _multi([{"entity_id": "", "target": 100}]).render_html(CELL, _row_state(None))
        assert _ROW_VALUE.findall(fragment) == ["0/100"], fragment
        assert _ROW_PERCENT.findall(fragment) == ["0%"], fragment

    def test_an_absent_row_keeps_its_label(self) -> None:
        """The row still says which sensor is down — only the numbers go."""
        fragment = _row().render_html(CELL, _row_state(_steps_entity("unavailable")))
        assert "STEPS" in fragment, fragment

    def test_absent_and_live_rows_share_one_column(self) -> None:
        """The percent column keeps its width, so the bars still end together."""
        widget = _multi(
            [
                {"entity_id": "sensor.steps", "target": 100},
                {"entity_id": "sensor.dead", "target": 100},
            ]
        )
        live = _steps_entity("50")
        dead = EntityState(entity_id="sensor.dead", state="unavailable", attributes={})
        state = WidgetState(entity=live, entities={"sensor.dead": dead}, now=NOW)
        fragment = widget.render_html(CELL, state)
        assert _ROW_PERCENT.findall(fragment) == ["50%", "--"], fragment
