"""``view.render_animated`` renders a loop once per distinct input.

The coordinator renders its screen on every refresh (10 s by default),
and the upload dedupe only compares the encoded bytes: it spares the
device's flash, not the CPU. An animated loop is many engine calls plus
a GIF encode, so it is memoized per layout on the exact input the engine
and the encoder see. These tests count engine calls.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from unittest.mock import patch

import pytest

from custom_components.geekmagic.animation import frame_timing
from custom_components.geekmagic.htmldoc import render_layers_image
from custom_components.geekmagic.renderer import Renderer
from custom_components.geekmagic.view import (
    assemble_widget_states,
    build_layout,
    render_animated,
)
from custom_components.geekmagic.widgets.html import HtmlWidget
from custom_components.geekmagic.widgets.state import EntityState

NOW = datetime(2026, 11, 16, 8, 30, tzinfo=UTC)
LOOP_SECONDS = 1.0
FRAMES = frame_timing(LOOP_SECONDS).frame_count
_PULSE = (
    "<style>@keyframes pulse{from{opacity:0.2}to{opacity:1}}</style>"
    '<div style="width:100%;height:100%;background:var(--primary);'
    'animation:pulse 1s linear infinite"></div>'
)


@dataclass
class _Data:
    """An empty ``FrameData``: these views read entity states only."""

    chart_history: dict = field(default_factory=dict)
    candlestick_data: dict = field(default_factory=dict)
    weather_forecasts: dict = field(default_factory=dict)
    source_images: dict = field(default_factory=dict)
    templates: dict = field(default_factory=dict)
    radar: dict = field(default_factory=dict)

    def picture(self, entity_id: str, kind: str) -> None:
        return None


def _layout():
    return build_layout(
        {
            "layout": "grid_2x2",
            "widgets": [
                {
                    "type": "html",
                    "slot": 0,
                    "options": {"html": _PULSE, "animate": True, "loop_seconds": LOOP_SECONDS},
                },
                {"type": "entity", "slot": 1, "entity_id": "sensor.temperature"},
            ],
        }
    )


def _states(layout, temperature: str = "21.5"):
    def get(entity_id: str) -> EntityState | None:
        if entity_id != "sensor.temperature":
            return None
        return EntityState(entity_id=entity_id, state=temperature, attributes={})

    return assemble_widget_states(layout, get, _Data(), NOW)


@pytest.fixture
def engine_calls():
    """Every ``render_layers`` call the animated path makes (one per frame)."""
    calls: list[Any] = []

    def counting(*args: Any, **kwargs: Any):
        calls.append(args)
        return render_layers_image(*args, **kwargs)

    with patch("custom_components.geekmagic.layouts.base.render_layers_image", counting):
        yield calls


def test_an_unchanged_view_is_rendered_once(engine_calls):
    renderer = Renderer()
    layout = _layout()

    first = render_animated(renderer, layout, _states(layout))
    # A new refresh: the states are rebuilt, the documents come out the same
    again = render_animated(renderer, layout, _states(layout))

    assert first is not None
    assert len(engine_calls) == FRAMES
    assert again is first


def test_the_remembered_loop_is_what_a_fresh_render_makes(engine_calls):
    renderer = Renderer()
    layout = _layout()
    render_animated(renderer, layout, _states(layout))
    remembered = render_animated(renderer, layout, _states(layout))

    fresh_layout = _layout()
    fresh = render_animated(renderer, fresh_layout, _states(fresh_layout))

    assert remembered is not None and fresh is not None
    assert remembered.gif == fresh.gif
    assert remembered.first_frame.tobytes() == fresh.first_frame.tobytes()


def test_a_changed_cell_renders_again(engine_calls):
    renderer = Renderer()
    layout = _layout()

    before = render_animated(renderer, layout, _states(layout, "21.5"))
    after = render_animated(renderer, layout, _states(layout, "23.0"))

    assert before is not None and after is not None
    assert len(engine_calls) == 2 * FRAMES
    assert after.gif != before.gif


def test_a_changed_frame_grid_renders_again(engine_calls):
    renderer = Renderer()
    layout = _layout()
    render_animated(renderer, layout, _states(layout))

    widget = layout.slots[0].widget
    assert isinstance(widget, HtmlWidget)
    widget.loop_seconds = 2.0
    render_animated(renderer, layout, _states(layout))

    assert len(engine_calls) == FRAMES + frame_timing(2.0).frame_count


def test_a_changed_rotation_renders_again(engine_calls):
    renderer = Renderer()
    layout = _layout()

    upright = render_animated(renderer, layout, _states(layout))
    turned = render_animated(renderer, layout, _states(layout), rotation=90)
    upright_again = render_animated(renderer, layout, _states(layout))

    assert upright is not None and turned is not None and upright_again is not None
    # One loop per layout: going back renders again
    assert len(engine_calls) == 3 * FRAMES
    assert turned.gif != upright.gif
    assert upright_again.gif == upright.gif


def test_the_upload_budget_outcome_is_remembered(engine_calls):
    """Over budget, the next refresh knows without rendering or encoding."""
    renderer = Renderer()
    layout = _layout()
    oversized = b"G" * 500_000

    with patch.object(Renderer, "to_gif", return_value=oversized) as to_gif:
        first = render_animated(renderer, layout, _states(layout))
        again = render_animated(renderer, layout, _states(layout))

    assert first is not None and again is first
    assert not again.fits_upload
    assert to_gif.call_count == 1
    assert len(engine_calls) == FRAMES


def test_a_failed_render_is_not_remembered(engine_calls):
    renderer = Renderer()
    layout = _layout()

    with patch.object(type(layout), "render_animation", return_value=None):
        assert render_animated(renderer, layout, _states(layout)) is None
    assert layout.animation_memo is None

    assert render_animated(renderer, layout, _states(layout)) is not None
    assert len(engine_calls) == FRAMES


def test_the_memo_key_holds_a_digest_not_the_documents(engine_calls):
    """A cell's document carries its pictures as data: URIs, and the memo
    lives as long as the layout — so it must keep a digest, not the HTML."""
    renderer = Renderer()
    layout = _layout()
    render_animated(renderer, layout, _states(layout))

    memo = layout.animation_memo
    assert memo is not None
    assert _PULSE not in repr(memo.key)
    assert "data:image" not in repr(memo.key)
    # The first key element is the sha256 hex digest of the layers.
    assert len(memo.key[0]) == 64
    int(memo.key[0], 16)


def test_the_lighter_loop_is_built_only_when_the_gif_is_over_budget(engine_calls):
    """An under-budget loop never pays for its fallback's documents."""
    renderer = Renderer()
    layout = _layout()
    layout.slots[0].widget.lighter_animation = lambda state: state

    built: list[int] = []
    real_layers = layout.animation_layers

    def counting(*args: Any, **kwargs: Any):
        built.append(1)
        return real_layers(*args, **kwargs)

    layout.animation_layers = counting

    with patch("custom_components.geekmagic.view.MAX_IMAGE_SIZE", 10**9):
        assert render_animated(renderer, layout, _states(layout)) is not None
    assert len(built) == 1

    built.clear()
    layout.animation_memo = None
    with patch("custom_components.geekmagic.view.MAX_IMAGE_SIZE", 1):
        assert render_animated(renderer, layout, _states(layout)) is not None
    assert len(built) == 2
