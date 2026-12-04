"""Text that runs past the side of an HTML widget's cell (``cellcheck``).

Ported from #308 without its Tailwind checks.
"""

from __future__ import annotations

import pytest

from custom_components.geekmagic import cellcheck
from custom_components.geekmagic.cellcheck import (
    cell_warnings,
    probe_text,
    text_overflow,
    text_overflow_px,
    text_past_edges,
)
from custom_components.geekmagic.engine import get_engine
from custom_components.geekmagic.layouts.fullscreen import FullscreenLayout
from custom_components.geekmagic.layouts.grid import Grid2x2
from custom_components.geekmagic.widgets import HtmlWidget, WidgetConfig
from custom_components.geekmagic.widgets.theme import THEMES
from scripts.generate_html_samples import EXAMPLES, EXAMPLES_DIR, widget_state

requires_engine = pytest.mark.skipif(get_engine() is None, reason="blitz-py not installed")

HERO = '<div class="cell"><div style="font-size: 82px; font-weight: 800">{{ state }}</div></div>'


def html(source: str, slot: int = 0, *, entity: str = "") -> HtmlWidget:
    return HtmlWidget(
        WidgetConfig(
            widget_type="html", slot=slot, entity_id=entity or None, options={"html": source}
        )
    )


def fullscreen(source: str, *, entity: str = "", theme: str = "watchos") -> FullscreenLayout:
    layout = FullscreenLayout()
    layout.theme = THEMES[theme]
    layout.set_widget(0, html(source, entity=entity))
    return layout


class TestProbeText:
    def test_probes_text_that_fills_its_element(self) -> None:
        """Text beside other elements isn't wrapped: a probe would be a new child."""
        probed, texts = probe_text("<div>Hello <b>big</b> world</div><p>alone</p>")
        assert list(texts.values()) == ["big", "alone"]
        assert probed.count('style="all: unset; display: inline-block"') == 2

    def test_leaves_style_svg_and_icons_alone(self) -> None:
        source = (
            "<style>.a::before { content: 'x'; }</style>"
            "<svg><text>label</text></svg>"
            '<span class="icon">\U000f0335</span>'
        )
        probed, texts = probe_text(source)
        assert texts == {}
        assert probed == source

    def test_attribute_with_a_bracket(self) -> None:
        """A ``>`` inside a quoted attribute is not the end of the tag."""
        _, texts = probe_text('<div class="[&>p]:mt-1" title="a > b">text</div>')
        assert list(texts.values()) == ["text"]

    def test_void_elements_and_entities(self) -> None:
        _, texts = probe_text("<div>a<br>b</div><p>&nbsp;x &amp; y</p>")
        assert list(texts.values()) == ["x & y"]


@requires_engine
class TestTextOverflow:
    def test_long_text_runs_past_the_side(self) -> None:
        doc = '<div style="white-space: nowrap; font-size: 82px">unavailable</div>'
        assert text_overflow(doc, 240, 240) == ["unavailable"]

    def test_says_how_far(self) -> None:
        doc = '<div style="white-space: nowrap; font-size: 82px">unavailable</div>'
        ((text, past),) = text_overflow_px(doc, 240, 240)
        assert text == "unavailable"
        assert 100 < past < 400  # the word is far wider than the 240px cell

    @pytest.mark.parametrize(
        "doc",
        [
            '<div style="width: 200px; overflow: hidden; text-overflow: ellipsis; '
            "white-space: nowrap; font-size: 40px\">Grandmother's Annexe Back Entrance</div>",
            "<style>.name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }"
            "</style><div style='width: 200px; font-size: 40px'>"
            "<div class='name'>Grandmother's Annexe Back Entrance</div></div>",
            "<style>.box .name { overflow: hidden }</style><div class='box' style='width: 200px'>"
            "<div class='name' style='white-space: nowrap; font-size: 40px'>"
            "Grandmother's Annexe Back Entrance</div></div>",
        ],
    )
    def test_text_its_element_clips_is_measured_as_shown(self, doc: str) -> None:
        """An ellipsis or overflow: hidden keeps the text inside: no false alarm."""
        assert text_past_edges(doc, 240, 240) == []

    def test_a_clipping_element_past_the_cell_still_counts(self) -> None:
        doc = (
            '<div style="width: 300px; overflow: hidden; white-space: nowrap; font-size: 40px">'
            "Grandmother's Annexe Back Entrance</div>"
        )
        ((text, past, edge),) = text_past_edges(doc, 240, 240)
        assert text.startswith("Grandmother's Annexe")
        assert edge == "side"
        assert 60 <= past <= 70  # the 300px box (from the 8px body margin), not the sentence

    def test_text_cut_off_at_the_bottom(self) -> None:
        doc = '<div style="padding-top: 220px; font-size: 30px">1 no data</div>'
        ((text, past, edge),) = text_past_edges(doc, 240, 240)
        assert (text, edge) == ("1 no data", "bottom")
        assert past > 10

    def test_icons_are_not_text(self) -> None:
        _, texts = probe_text('<div style="font-size: 300px">&#xF0335;</div>')
        assert texts == {}

    def test_text_that_fits(self) -> None:
        doc = '<div style="font-size: 40px; text-align: center">21.5°C</div>'
        assert text_overflow(doc, 240, 240) == []

    def test_rows_clipped_off_the_bottom_are_not_reported(self) -> None:
        """A list clipped with overflow: hidden is a design, not a bleed."""
        rows = "".join(f"<div style='height: 60px'>Row {i}</div>" for i in range(8))
        doc = f"<div style='height: 240px; overflow: hidden'>{rows}</div>"
        assert text_overflow(doc, 240, 240) == []

    def test_long_text_is_shortened_in_the_report(self) -> None:
        doc = f'<div style="white-space: nowrap; font-size: 30px">{"x" * 80}</div>'
        (snippet,) = text_overflow(doc, 240, 240)
        assert len(snippet) == 32
        assert snippet.endswith("…")

    def test_one_template_per_cell_size(self) -> None:
        """A new Template per check leaked ~34 KB (a native thread each)."""
        cellcheck._TEMPLATES.clear()
        text_overflow("<div>a</div>", 120, 90)
        first = cellcheck._TEMPLATES[(120, 90)]
        text_overflow("<div>b</div>", 120, 90)
        assert cellcheck._TEMPLATES[(120, 90)] is first
        assert len(cellcheck._TEMPLATES) == 1

    def test_a_later_style_block_wins(self) -> None:
        """Every time, though one template is reused (it cascades blocks by node id)."""
        for size in (90, 100, 110, 120):
            doc = (
                f"<style>.a {{ font-size: {size}px; white-space: nowrap; }}</style>"
                "<style>.a { font-size: 10px; }</style><div class='a'>unavailable</div>"
            )
            assert text_overflow(doc, 114, 114) == [], size

    def test_probe_ignores_styles_aimed_at_spans(self) -> None:
        doc = "<style>span { padding: 0 200px }</style><div><span>fits</span></div>"
        assert text_overflow(doc, 240, 240) == []


@requires_engine
class TestCellWarnings:
    def test_overflow_per_slot(self) -> None:
        layout = Grid2x2()
        layout.set_widget(0, html(HERO, 0, entity="sensor.living_temp"))
        layout.set_widget(2, html("<div>fine</div>", 2))
        states = {i: widget_state("sensor.living_temp") for i in (0, 2)}

        warnings = [w.as_dict() for w in cell_warnings(layout, states)]

        assert warnings == [{"slot": 0, "kind": "overflow", "items": ["21.5"]}]

    def test_no_html_widget_no_work(self, monkeypatch) -> None:
        layout = Grid2x2()
        calls: list[object] = []
        monkeypatch.setattr(layout, "cell_documents", calls.append)
        assert cell_warnings(layout, {}) == []
        assert calls == []  # the other widgets weren't rendered again

    @pytest.mark.parametrize("theme", sorted(THEMES))
    def test_the_gallery_fits(self, theme: str) -> None:
        """Every gallery template fits, in every theme: no false positives.

        Except one true positive: the themes with a wide face push the
        rings' "486 kcal" past the side (#308 sizes it with ``fit()``).
        """
        for stem, entity_id, _ in EXAMPLES:
            source = (EXAMPLES_DIR / f"{stem}.html").read_text()
            layout = fullscreen(source, entity=entity_id, theme=theme)
            expected = KNOWN_OVERFLOW.get((stem, theme), [])
            warnings = [w.as_dict() for w in cell_warnings(layout, {0: widget_state(entity_id)})]
            assert warnings == expected, stem


KNOWN_OVERFLOW = {
    ("activity_rings", theme): [{"slot": 0, "kind": "overflow", "items": ["486 kcal"]}]
    for theme in ("blueprint", "ink", "minimal", "retro")
}
