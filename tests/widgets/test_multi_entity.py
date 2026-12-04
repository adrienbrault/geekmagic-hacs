"""Multi Entity widget: a titled list of entity values."""

from __future__ import annotations

import re
from dataclasses import replace
from html import unescape
from typing import Any

import pytest

from custom_components.geekmagic.htmldoc import CellContext
from custom_components.geekmagic.icons import get_mdi_char
from custom_components.geekmagic.layouts.base import Layout
from custom_components.geekmagic.layouts.fullscreen import FullscreenLayout
from custom_components.geekmagic.layouts.grid import Grid2x2, Grid3x3
from custom_components.geekmagic.widgets import WIDGET_CLASSES, build_widget
from custom_components.geekmagic.widgets._cellkit import cell_box_px, cell_padding
from custom_components.geekmagic.widgets._textfit import metrics_for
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


# One reading far too long for a small cell, beside two ordinary ones.
LONG_TEXT = ("Finished, door locked for 2 more minutes", "")
LONG_NUMBER = ("123456.789", "kWh")
HUGE_NUMBER = ("123456789.123", "kWh")


def _long_reading_widget(show_name: bool = True) -> MultiEntityWidget:
    return MultiEntityWidget(
        WidgetConfig(
            widget_type="multi_entity",
            slot=0,
            options={
                "title": "Home",
                "show_name": show_name,
                "entities": [
                    {"entity_id": "sensor.long"},
                    {"entity_id": "sensor.temp"},
                    {"entity_id": "sensor.humidity"},
                ],
            },
        )
    )


def _long_reading_state(reading: tuple[str, str]) -> WidgetState:
    rows = {
        "sensor.long": (*reading, "Washer"),
        "sensor.temp": ("21.5", "°C", "Temp"),
        "sensor.humidity": ("48", "%", "Humidity"),
    }
    return WidgetState(
        entity=None,
        entities={
            entity_id: EntityState(
                entity_id=entity_id,
                state=value,
                attributes={"unit_of_measurement": unit, "friendly_name": name},
            )
            for entity_id, (value, unit, name) in rows.items()
        },
    )


def _cell(layout: type[Layout]) -> CellContext:
    x1, y1, x2, y2 = layout().slots[0].rect
    return CellContext(width=x2 - x1, height=y2 - y1, slot_index=0, theme=DEFAULT_THEME)


_ROW = re.compile(r'<div style="[^"]*gap: ([\d.]+)px">(.*?)</div>')
_ITEM = re.compile(r'<span[^>]*style="([^"]*)"[^>]*>([^<]*)</span>')
_PX = re.compile(r"font-size: ([\d.]+)px")


def _px(style: str) -> float:
    match = _PX.search(style)
    assert match is not None, style
    return float(match[1])


def _rows(html: str) -> list[tuple[float, list[tuple[str, str]]]]:
    """Each row's flex gap and its items as (style, text)."""
    return [
        (float(gap), [(style, unescape(text)) for style, text in _ITEM.findall(inner)])
        for gap, inner in _ROW.findall(html)
    ]


def _readings(html: str) -> list[tuple[str, float]]:
    """Every reading the rows show, with its font size."""
    return [
        (text, _px(style))
        for _gap, items in _rows(html)
        for style, text in items
        if "font-weight: 700" in style
    ]


def _names(html: str) -> list[str]:
    return [
        text for _gap, items in _rows(html) for style, text in items if "font-weight: 600" in style
    ]


def _row_widths(ctx: CellContext, html: str) -> list[float]:
    """How wide each row's content sets, measured the way the engine shapes it."""
    tm = replace(metrics_for(ctx.theme), uppercase=False)
    widths = []
    for gap, items in _rows(html):
        total = gap * (len(items) - 1)
        for style, text in items:
            if "font-weight: 700" in style:
                total += tm.width(text, _px(style), "bold")
            elif "font-weight: 600" in style:
                total += tm.width(text, _px(style), "semibold")
            elif match := re.search(r"(?:^|; )width: ([\d.]+)px", style):
                total += float(match[1])  # the icon (or dot) column
        widths.append(total)
    return widths


def _fits(ctx: CellContext, html: str) -> bool:
    avail, _usable_h = cell_box_px(ctx, *cell_padding(ctx))
    return all(width <= avail for width in _row_widths(ctx, html))


@pytest.mark.parametrize("show_name", [True, False], ids=["names", "no-names"])
@pytest.mark.parametrize("layout", [Grid2x2, Grid3x3], ids=["2x2", "3x3"])
def test_long_text_truncates_inside_the_cell(layout: type[Layout], show_name: bool):
    """A text reading too long for the cell ends in "…" instead of running off it."""
    ctx = _cell(layout)
    html = _long_reading_widget(show_name).render_html(ctx, _long_reading_state(LONG_TEXT))

    assert _fits(ctx, html)
    (long, long_px), (temp, _), (humidity, _) = _readings(html)
    assert long.endswith("…")
    assert LONG_TEXT[0].startswith(long[:-1])
    assert long_px >= MultiEntityWidget._VALUE_MIN_PX
    # The others are not cut down for it.
    assert (temp, humidity) == ("21.5°C", "48%")


@pytest.mark.parametrize("show_name", [True, False], ids=["names", "no-names"])
@pytest.mark.parametrize(
    ("layout", "shown"),
    [(Grid2x2, "123456.789 kWh"), (Grid3x3, "123456.789")],
    ids=["2x2", "3x3"],
)
def test_long_number_keeps_every_digit(layout: type[Layout], shown: str, show_name: bool):
    """A number shrinks on its own, then drops its unit; it never loses a digit.

    Names that would force it into a cut go first, and the other readings
    keep the size a short reading in its place leaves them.
    """
    ctx = _cell(layout)
    html = _long_reading_widget(show_name).render_html(ctx, _long_reading_state(LONG_NUMBER))
    short = _long_reading_widget(show_name=False).render_html(ctx, _long_reading_state(("Off", "")))

    assert _fits(ctx, html)
    assert _names(html) == []
    (number, _px), *others = _readings(html)
    assert number == shown
    assert others == _readings(short)[1:]


def test_number_too_long_even_bare_is_cut_last():
    ctx = _cell(Grid3x3)
    html = _long_reading_widget().render_html(ctx, _long_reading_state(HUGE_NUMBER))

    assert _fits(ctx, html)
    (number, px), *_others = _readings(html)
    assert number.endswith("…")
    assert HUGE_NUMBER[0].startswith(number[:-1])
    # One step below the floor before the cut, no further.
    assert px == pytest.approx(MultiEntityWidget._VALUE_MIN_PX * 0.9)


@pytest.mark.parametrize(
    ("reading", "layout"),
    [(LONG_TEXT, Grid2x2), (LONG_TEXT, FullscreenLayout), (HUGE_NUMBER, FullscreenLayout)],
    ids=["text-2x2", "text-1x1", "number-1x1"],
)
def test_one_long_reading_keeps_every_rows_name(reading: tuple[str, str], layout: type[Layout]):
    """The long reading is fitted beside its name instead of dropping every name."""
    ctx = _cell(layout)
    widget = _long_reading_widget()
    html = widget.render_html(ctx, _long_reading_state(reading))
    short = widget.render_html(ctx, _long_reading_state(("Off", "")))

    assert _fits(ctx, html)
    names = _names(html)
    assert len(names) == 3
    assert names[:2] == ["Washer", "Temp"]
    assert _readings(html)[1:] == _readings(short)[1:]


@pytest.mark.parametrize("show_name", [True, False], ids=["names", "no-names"])
@pytest.mark.parametrize("layout", [Grid2x2, Grid3x3], ids=["2x2", "3x3"])
def test_one_long_reading_does_not_shrink_the_others(layout: type[Layout], show_name: bool):
    """A reading that cannot fit even at the floor size truncates on its own.

    The others keep the size a short reading in its place leaves them,
    instead of all shrinking to the floor for it.
    """
    ctx = _cell(layout)
    widget = _long_reading_widget(show_name)
    short = widget.render_html(ctx, _long_reading_state(("Off", "")))
    long = widget.render_html(ctx, _long_reading_state(LONG_TEXT))
    assert _readings(long)[1:] == _readings(short)[1:]


def test_a_reading_that_fits_only_without_names_still_drops_them():
    """Dropping the names saves a reading that fits its row alone, as before.

    Only a reading too long for its row either way is fitted on its own.
    """
    ctx = _cell(Grid2x2)
    html = _long_reading_widget().render_html(ctx, _long_reading_state(("1013.25", "hPa")))

    assert _names(html) == []
    sizes = {px for _text, px in _readings(html)}
    assert len(sizes) == 1  # one shared size, as before
    assert [text for text, _px in _readings(html)] == ["1013.25 hPa", "21.5°C", "48%"]
    assert _fits(ctx, html)


def test_names_go_before_a_long_reading_is_cut_to_a_stub():
    """In a narrow cell the names would leave the long reading only "F…"."""
    state = _long_reading_state(LONG_TEXT)
    for entity_id, value in (("sensor.temp", "1"), ("sensor.humidity", "2")):
        state.entities[entity_id] = EntityState(
            entity_id=entity_id, state=value, attributes={"friendly_name": "Temp"}
        )
    html = _long_reading_widget().render_html(_cell(Grid3x3), state)

    assert _names(html) == []
    long, _size = _readings(html)[0]
    assert long.endswith("…")
    assert len(long) > 4
