"""What is wrong with each cell: one collector for agents and the panel."""

from __future__ import annotations

from typing import Any, cast

import pytest

from custom_components.geekmagic.engine import get_engine
from custom_components.geekmagic.preview import MockHass
from custom_components.geekmagic.problems import (
    Problem,
    merge,
    render_checked,
    view_problems,
)
from custom_components.geekmagic.renderer import Renderer
from custom_components.geekmagic.view import build_layout, render_still
from custom_components.geekmagic.widgets.clock import ClockWidget
from custom_components.geekmagic.widgets.state import WidgetState

requires_engine = pytest.mark.skipif(get_engine() is None, reason="blitz-py not installed")


def _states() -> Any:
    hass = cast("Any", MockHass())
    hass.states.set("sensor.temp", "21.5", {"unit_of_measurement": "°C"})
    hass.states.set("sensor.broken", "unavailable")
    hass.states.set("binary_sensor.door", "off")
    return hass.states.get


def _found(widgets: list[dict[str, Any]], layout: str = "grid_3x3") -> dict[int, list[Problem]]:
    view = {"layout": layout, "widgets": widgets}
    return view_problems(view, len(build_layout(view).slots), _states())


def _kinds(found: dict[int, list[Problem]]) -> dict[int, list[tuple[str, dict[str, Any]]]]:
    return {slot: [(p.kind, p.data) for p in problems] for slot, problems in found.items()}


def test_problems_known_before_rendering_carry_their_kind_and_fields() -> None:
    found = _found(
        [
            {"type": "entity", "slot": 0, "entity_id": "sensor.gone"},
            {"type": "entity", "slot": 1, "entity_id": "sensor.broken"},
            {"type": "gauge", "slot": 2, "entity_id": "binary_sensor.door"},
            {"type": "nope", "slot": 3},
            {
                "type": "gauge",
                "slot": 4,
                "entity_id": "sensor.temp",
                "options": {"style": "dial", "min": "0", "precision": 9, "stale": 1},
            },
            {"type": "html", "slot": 5, "options": {"html": "  "}},
            {"type": "html", "slot": 6, "options": {"html": "{{ oops"}},
            {"type": "html", "slot": 7, "options": {"html": "{{ value | float }}{{ is_number }}"}},
            {"type": "html", "slot": 8, "options": {"html": "<style>@keyframes x {}</style>"}},
        ]
    )
    kinds = _kinds(found)
    assert kinds[0] == [("entity_missing", {"entity_id": "sensor.gone"})]
    assert kinds[1] == [
        ("entity_unavailable", {"entity_id": "sensor.broken", "state": "unavailable"})
    ]
    assert kinds[2] == [
        ("not_numeric", {"entity_id": "binary_sensor.door", "state": "off", "widget": "gauge"})
    ]
    assert kinds[3] == [("unknown_type", {"type": "nope"})]
    assert [kind for kind, _ in kinds[4]] == [
        "option_value",
        "option_not_number",
        "option_out_of_range",
        "unknown_option",
    ]
    assert kinds[4][0][1] == {
        "option": "style",
        "value": "dial",
        "accepted": ["bar", "ring", "arc"],
    }
    assert kinds[4][1][1] == {"option": "min", "value": "0"}
    assert kinds[4][2][1] == {"option": "precision", "value": 9, "min": 0, "max": 5}
    assert kinds[4][3][1] == {"option": "stale"}
    assert kinds[5] == [("html_empty", {})]
    assert [kind for kind, _ in kinds[6]] == ["template_error"]
    assert found[6][0].message.startswith("template syntax error on line 1")
    assert kinds[7] == [("template_names", {"names": ["is_number", "value"]})]
    assert kinds[8] == [("keyframes_still", {})]


def test_an_empty_slot_is_reported_and_widgets_past_the_layout_are_not() -> None:
    found = _found(
        [{"type": "clock", "slot": 0}, {"type": "entity", "slot": 9, "entity_id": "sensor.gone"}],
        layout="grid_2x2",
    )
    assert _kinds(found) == {1: [("empty", {})], 2: [("empty", {})], 3: [("empty", {})]}


def test_merge_keeps_each_message_once() -> None:
    syntax = Problem("template_error", "template syntax error on line 1: x")
    again = Problem("render", "template syntax error on line 1: x")
    other = Problem("render", "the widget failed to render: RuntimeError: boom")
    assert merge({2: [syntax]}, {2: [again, other], 0: []}) == {2: [syntax, other]}


# An overlong unbreakable line, with the HTML widget's default fitting turned off
_PAST_THE_SIDE = (
    "<style>:root { --text-shrink: none; }</style>"
    "<div class='cell'><div style='font-size: 60px; white-space: nowrap'>Partly cloudy</div></div>"
)
_CUT_AT_10PX = (
    "<div class='cell'><div style='font-size: 60px; white-space: nowrap'>"
    "Partly cloudy, windy and cold</div></div>"
)


@requires_engine
def test_render_checked_reports_cut_text_and_draws_the_same_frame() -> None:
    layout = build_layout(
        {
            "layout": "grid_2x2",
            "widgets": [
                {"type": "html", "slot": 0, "options": {"html": _PAST_THE_SIDE}},
                {"type": "html", "slot": 1, "options": {"html": _CUT_AT_10PX}},
                {"type": "clock", "slot": 2},
            ],
        }
    )
    states = {slot.index: WidgetState() for slot in layout.slots}
    renderer = Renderer()
    image, found = render_checked(renderer, layout, states)

    assert renderer.to_png(image) == renderer.to_png(render_still(renderer, layout, states))
    (overflow,) = found[0]
    assert overflow.kind == "text_overflow"
    assert overflow.data["texts"] == ["Partly cloudy"]
    assert overflow.data["px"][0] > 0
    assert overflow.message.startswith('text runs past the side of the cell: "Partly cloudy" by ')
    assert [(p.kind, p.data) for p in found[1]] == [
        ("text_ellipsis", {"texts": ["Partly cloudy, windy and cold"]})
    ]
    assert 2 not in found


@requires_engine
@pytest.mark.parametrize("layout_name", ["grid_2x3", "grid_3x3"])
def test_a_template_error_is_not_also_reported_as_cut_text(layout_name: str) -> None:
    """Classic's narrow cells cut the error placeholder's own "TEMPLATE ERROR"."""
    layout = build_layout(
        {
            "layout": layout_name,
            "theme": "classic",
            "widgets": [{"type": "html", "slot": 0, "options": {"html": "{{ 1 / 0 }}"}}],
        }
    )
    states = {slot.index: WidgetState() for slot in layout.slots}
    _, found = render_checked(Renderer(), layout, states)
    assert [(p.kind, p.message) for p in found[0]] == [
        ("render", "template error: ZeroDivisionError: division by zero")
    ]


def test_render_checked_reports_a_widget_that_raised(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_: Any) -> str:
        raise RuntimeError("boom")

    monkeypatch.setattr(ClockWidget, "render_html", boom)
    layout = build_layout({"layout": "fullscreen", "widgets": [{"type": "clock", "slot": 0}]})
    _, found = render_checked(Renderer(), layout, {})
    assert [(p.kind, p.message) for p in found[0]] == [
        ("render", "the widget failed to render: RuntimeError: boom")
    ]
