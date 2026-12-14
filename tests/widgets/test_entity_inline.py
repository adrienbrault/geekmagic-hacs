"""Tests for the EntityWidget single-row inline layout (GitHub issue #194)."""

from __future__ import annotations

import re

import pytest

from custom_components.geekmagic.cellcheck import text_overflow
from custom_components.geekmagic.htmldoc import CellContext, build_cell_document
from custom_components.geekmagic.widgets.base import WidgetConfig
from custom_components.geekmagic.widgets.entity import EntityWidget
from custom_components.geekmagic.widgets.state import EntityState, WidgetState
from custom_components.geekmagic.widgets.theme import THEME_CLASSIC, THEME_WATCHOS


def _entity(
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
        ctx = CellContext(width=228, height=72, slot_index=0, theme=THEME_WATCHOS)
        state = WidgetState(entity=_entity())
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

    WIDE_SHORT = CellContext(width=228, height=72, slot_index=0, theme=THEME_WATCHOS)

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
        frag = widget.render_html(self.WIDE_SHORT, WidgetState(entity=_entity()))
        assert 'class="cell row"' in frag
        assert "justify-content: space-between" in frag
        assert "align-items: center" in frag
        assert 'class="icon"' in frag
        assert "TEMP" in frag
        assert ">22.5<" in frag
        assert ">°C</span>" in frag

    def test_inline_value_is_larger_than_stacked_in_short_wide_cell(self) -> None:
        state = WidgetState(entity=_entity(friendly_name="Temp"))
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
        state = WidgetState(entity=_entity(friendly_name="Temp"))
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
        frag = widget.render_html(self.WIDE_SHORT, WidgetState(entity=_entity()))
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
        frag = widget.render_html(self.WIDE_SHORT, WidgetState(entity=_entity()))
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
        entity = _entity(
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
        num_hint = num_w.hero_hint(self.WIDE_SHORT, WidgetState(entity=_entity()))
        assert num_hint is not None
        assert num_hint[0] == "inline_num"
        assert num_hint[1] > 20.0

        door = _entity(
            "binary_sensor.door", "on", friendly_name="Door", unit=None, device_class="door"
        )
        word_hint = word_w.hero_hint(self.WIDE_SHORT, WidgetState(entity=door))
        assert word_hint is not None
        assert word_hint[0] == "inline_word"

        assert num_w.hero_hint(self.WIDE_SHORT, WidgetState(entity=None)) is None

        capped_ctx = CellContext(
            width=228,
            height=72,
            slot_index=0,
            theme=THEME_WATCHOS,
            extra={"hero_px_cap": 28.0},
        )
        frag = num_w.render_html(capped_ctx, WidgetState(entity=_entity()))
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
        ctx = CellContext(width=w, height=h, slot_index=0, theme=theme)
        widget = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.probe",
                label=label,
                options=options,
            )
        )
        entity = _entity("sensor.probe", value, friendly_name=label, unit=unit)
        frag = widget.render_html(ctx, WidgetState(entity=entity))
        doc = build_cell_document(frag, theme)
        assert text_overflow(doc, w, h) == [], f"overflow at {size} ({theme.name}): {options}"
