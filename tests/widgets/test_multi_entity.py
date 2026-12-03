"""Multi Entity widget: a titled list of entity values."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.geekmagic.htmldoc import CellContext
from custom_components.geekmagic.icons import get_mdi_char
from custom_components.geekmagic.widgets import WIDGET_CLASSES, build_widget
from custom_components.geekmagic.widgets.base import WidgetConfig
from custom_components.geekmagic.widgets.multi_entity import MultiEntityWidget
from custom_components.geekmagic.widgets.state import EntityState, WidgetState
from custom_components.geekmagic.widgets.theme import DEFAULT_THEME

ENTITIES: list[dict[str, Any]] = [
    {"entity_id": "sensor.living_temp", "label": "Living"},
    {"entity_id": "sensor.living_humidity", "label": "", "icon": ""},
]


def _ctx(width: int = 240, height: int = 240) -> CellContext:
    return CellContext(width=width, height=height, slot_index=0, theme=DEFAULT_THEME)


def _widget(**options: Any) -> MultiEntityWidget:
    return MultiEntityWidget(
        WidgetConfig(
            widget_type="multi_entity",
            slot=0,
            options={"title": "Climate", "entities": ENTITIES, **options},
        )
    )


def _state(temp: str = "21.46", humidity: str = "48") -> WidgetState:
    entities = {
        "sensor.living_temp": EntityState(
            entity_id="sensor.living_temp",
            state=temp,
            attributes={
                "unit_of_measurement": "°C",
                "device_class": "temperature",
                "friendly_name": "Living Temperature",
            },
        ),
        "sensor.living_humidity": EntityState(
            entity_id="sensor.living_humidity",
            state=humidity,
            attributes={
                "unit_of_measurement": "%",
                "device_class": "humidity",
                "friendly_name": "Living Humidity",
            },
        ),
    }
    return WidgetState(entity=None, entities=entities)


def _glyph(icon: str) -> str:
    return f"&#x{ord(get_mdi_char(icon)):X};"


def test_registered_and_built_from_panel_config():
    assert WIDGET_CLASSES["multi_entity"] is MultiEntityWidget
    widget = build_widget({"type": "multi_entity", "slot": 0, "options": {"entities": ENTITIES}})
    assert isinstance(widget, MultiEntityWidget)
    assert widget.get_entities() == ["sensor.living_temp", "sensor.living_humidity"]


def test_rows_show_title_names_values_and_icons():
    html = _widget().render_html(_ctx(), _state())
    assert "CLIMATE" in html.upper()
    assert "Living" in html
    # A blank label falls back to the entity's friendly name.
    assert "Living Humidity" in html
    assert "21.46°C" in html
    assert "48%" in html
    assert _glyph("mdi:thermometer") in html


def test_value_is_theme_text_not_a_tint():
    html = _widget().render_html(_ctx(), _state())
    assert 'color: var(--text-primary)">21.46°C' in html


def test_precision_and_word_units():
    widget = _widget(precision=1)
    html = widget.render_html(_ctx(), _state())
    assert "21.5°C" in html
    assert "48.0%" in html


@pytest.mark.parametrize("state", ["unavailable", "unknown", ""])
def test_missing_reading_is_a_placeholder(state: str):
    html = _widget().render_html(_ctx(), _state(temp=state))
    assert "--" in html
    assert "Unavailable" not in html


def test_show_unit_off():
    html = _widget(show_unit=False).render_html(_ctx(), _state())
    assert "°C" not in html
    assert "21.46" in html


def test_title_can_be_hidden():
    html = _widget(show_title=False).render_html(_ctx(), _state())
    assert "CLIMATE" not in html.upper()


def test_names_can_be_hidden():
    html = _widget(show_name=False).render_html(_ctx(), _state())
    assert "Living" not in html
    assert "21.46°C" in html


def test_icons_can_be_hidden():
    html = _widget(show_icon=False).render_html(_ctx(), _state())
    assert _glyph("mdi:thermometer") not in html
    assert "Living" in html


def test_narrow_cell_drops_names_instead_of_overlapping():
    html = _widget().render_html(_ctx(width=72, height=236), _state())
    assert "Living" not in html
    assert "21.46°C" in html


def test_empty_list_renders_a_placeholder_row():
    widget = MultiEntityWidget(WidgetConfig(widget_type="multi_entity", slot=0, options={}))
    html = widget.render_html(_ctx(), WidgetState(entity=None, entities={}))
    assert "--" in html
