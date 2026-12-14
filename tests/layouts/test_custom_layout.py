"""Tests for declarative custom split/merge grid layouts."""

from __future__ import annotations

import pytest

from custom_components.geekmagic.const import CONF_CUSTOM_SLOTS, LAYOUT_CUSTOM
from custom_components.geekmagic.layouts.custom import (
    DEFAULT_CUSTOM_SLOTS,
    MAX_CUSTOM_SLOTS,
    CustomLayout,
    normalize_custom_slots,
)
from custom_components.geekmagic.view import build_layout


class TestCustomLayout:
    """Tests for CustomLayout and normalize_custom_slots."""

    def test_custom_layout_computes_non_overlapping_slots(self):
        view_config = {
            "layout": LAYOUT_CUSTOM,
            "theme": "watchos",
            CONF_CUSTOM_SLOTS: [
                [0.0, 0.0, 0.5, 1.0],
                [0.5, 0.0, 0.25, 0.5],
                [0.75, 0.0, 0.25, 0.5],
                [0.5, 0.5, 0.5, 0.5],
            ],
            "widgets": [
                {"type": "clock", "slot": 0},
                {"type": "entity", "slot": 1, "entity_id": "sensor.a"},
                {"type": "entity", "slot": 2, "entity_id": "sensor.b"},
                {"type": "entity", "slot": 3, "entity_id": "sensor.c"},
            ],
        }
        layout = build_layout(view_config)
        assert isinstance(layout, CustomLayout)
        assert layout.get_slot_count() == 4
        rects = [slot.rect for slot in layout.slots]
        # Left hero takes left half, full height
        assert rects[0][2] < rects[1][0]
        assert rects[0][3] > 220
        # Top-right two cells sit side-by-side above bottom-right wide cell
        assert rects[1][2] < rects[2][0]
        assert rects[1][3] < rects[3][1]
        for x1, y1, x2, y2 in rects:
            assert 0 <= x1 < x2 <= 240
            assert 0 <= y1 < y2 <= 240

    def test_custom_layout_falls_back_cleanly_on_invalid_slots(self):
        layout = build_layout({"layout": LAYOUT_CUSTOM, CONF_CUSTOM_SLOTS: "bad"})
        assert isinstance(layout, CustomLayout)
        assert layout.get_slot_count() == len(DEFAULT_CUSTOM_SLOTS)

    def test_normalize_custom_slots_caps_at_max_and_clamps(self):
        raw = [[0.0, 0.0, 0.5, 0.5]] * (MAX_CUSTOM_SLOTS + 5)
        assert len(normalize_custom_slots(raw)) == MAX_CUSTOM_SLOTS
        clamped = normalize_custom_slots([[0.8, 0.8, 0.5, 0.5]])
        assert len(clamped) == 1
        assert clamped[0] == pytest.approx((0.8, 0.8, 0.2, 0.2))
        assert normalize_custom_slots([["bad", 0, 1, 1], [-0.1, 0, 0.5, 0.5]]) == list(
            DEFAULT_CUSTOM_SLOTS
        )
