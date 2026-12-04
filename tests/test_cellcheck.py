"""Text that runs past the side of an HTML widget's cell (``cellcheck``).

Ported from #308 without its Tailwind checks. HTML widget text shrinks to
fit by default, so the cell checks also report what that fitting cuts
with "…" even at its minimum.
"""

from __future__ import annotations

import pytest

from custom_components.geekmagic import cellcheck
from custom_components.geekmagic.cellcheck import (
    cell_warnings,
    probe_text,
    text_cut_at_minimum,
    text_overflow,
    text_overflow_px,
    text_past_edges,
)
from custom_components.geekmagic.engine import get_engine
from custom_components.geekmagic.htmldoc import CellContext, build_cell_document
from custom_components.geekmagic.layouts.fullscreen import FullscreenLayout
from custom_components.geekmagic.layouts.grid import Grid2x2
from custom_components.geekmagic.widgets import EntityWidget, HtmlWidget, WidgetConfig
from custom_components.geekmagic.widgets.state import EntityState, WidgetState
from custom_components.geekmagic.widgets.theme import DEFAULT_THEME, THEMES
from scripts.generate_html_samples import EXAMPLES, EXAMPLES_DIR, widget_state

requires_engine = pytest.mark.skipif(get_engine() is None, reason="blitz-py not installed")

HERO = '<div class="cell"><div style="font-size: 82px; font-weight: 800">{{ state }}</div></div>'
# One line: too long a value can't wrap, so fitting shrinks it, then cuts it
LINE = HERO.replace("800", "800; white-space: nowrap")
# The same, with text fitting turned off
NO_FIT = "<style>:root { --text-shrink: none; }</style>" + LINE
LONG = "Living room temperature sensor unavailable"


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
        """Every time, though one template is reused (in document order since blitz-py 0.8.1)."""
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
class TestTextCutAtMinimum:
    """What the HTML widget's default fitting cuts with "…" (still too wide at 10px)."""

    @staticmethod
    def cell(source: str, state: str, width: int = 114) -> str:
        """``source`` as an HTML widget renders it, in a ``width``-square cell document."""
        widget = html(source, entity="sensor.x")
        ctx = CellContext(width=width, height=width, theme=DEFAULT_THEME)
        fragment = widget.render_html(ctx, WidgetState(entity=EntityState("sensor.x", state)))
        return build_cell_document(fragment, DEFAULT_THEME)

    def test_text_still_too_wide_at_the_minimum(self) -> None:
        assert text_cut_at_minimum(self.cell(LINE, LONG), 114, 114) == [
            "Living room temperature sensor …"
        ]

    def test_text_that_only_shrank(self) -> None:
        """82px "unavailable" fits a 114px cell at about 20px: nothing is cut."""
        doc = self.cell(LINE, "unavailable")
        assert text_cut_at_minimum(doc, 114, 114) == []
        assert text_past_edges(doc, 114, 114) == []

    def test_a_row_item_squeezed_to_nothing(self) -> None:
        """A flex: 1 item left no room is all cut, though it never leaves the cell."""
        row = (
            "<div style='display: flex; gap: 8px; padding: 10px'>"
            "<span style='min-width: 30px'>A</span>"
            "<span style='flex: 1; font-size: 16px; white-space: nowrap'>{{ state }}</span>"
            "<span style='font-size: 20px; white-space: nowrap'>4 min</span></div>"
        )
        assert text_cut_at_minimum(self.cell(row, "Marne-la-Vallée"), 114, 114) == [
            "Marne-la-Vallée"
        ]
        assert text_cut_at_minimum(self.cell(row, "Marne-la-Vallée", 240), 240, 240) == []

    def test_fitting_turned_off_overflows_instead(self) -> None:
        doc = self.cell(NO_FIT, LONG)
        assert text_cut_at_minimum(doc, 114, 114) == []
        assert [edge for _, _, edge in text_past_edges(doc, 114, 114)] == ["side"]

    @pytest.mark.parametrize(
        "own",
        [
            ".v { --text-shrink: 14px ellipsis; }",
            ".v { overflow: hidden; text-overflow: ellipsis; }",
        ],
    )
    def test_a_templates_own_ellipsis_is_deliberate(self, own: str) -> None:
        source = f"<style>{own}</style>" + LINE.replace("<div style", '<div class="v" style')
        assert text_cut_at_minimum(self.cell(source, LONG), 114, 114) == []

    def test_documents_without_the_default(self) -> None:
        """A built-in widget's cell (no default fitting) reports exactly as before."""
        doc = build_cell_document(
            '<div style="white-space: nowrap; font-size: 82px">unavailable</div>', DEFAULT_THEME
        )
        assert text_cut_at_minimum(doc, 240, 240) == []
        assert text_overflow(doc, 240, 240) == ["unavailable"]


@requires_engine
class TestCellWarnings:
    def test_overflow_per_slot(self) -> None:
        layout = Grid2x2()
        layout.set_widget(0, html(NO_FIT, 0, entity="sensor.living_temp"))
        layout.set_widget(2, html("<div>fine</div>", 2))
        states = {i: widget_state("sensor.living_temp") for i in (0, 2)}

        warnings = [w.as_dict() for w in cell_warnings(layout, states)]

        assert warnings == [{"slot": 0, "kind": "overflow", "items": ["21.5"]}]

    def test_cut_text_per_slot(self) -> None:
        """Text cut with "…" is reported; text that only shrank (slot 1) isn't."""
        layout = Grid2x2()
        for slot in (0, 1):
            layout.set_widget(slot, html(LINE, slot, entity=f"sensor.s{slot}"))
        states = {
            0: WidgetState(entity=EntityState("sensor.s0", LONG)),
            1: WidgetState(entity=EntityState("sensor.s1", "unavailable")),
        }

        warnings = [w.as_dict() for w in cell_warnings(layout, states)]

        assert warnings == [
            {"slot": 0, "kind": "ellipsis", "items": ["Living room temperature sensor …"]}
        ]

    def test_built_in_widgets_are_not_checked(self) -> None:
        """Only HTML cells: a built-in beside one is reported as before, not at all."""
        layout = Grid2x2()
        layout.set_widget(0, html(LINE, 0, entity="sensor.s0"))
        layout.set_widget(
            1, EntityWidget(WidgetConfig(widget_type="entity", slot=1, entity_id="sensor.s1"))
        )
        long_name = {"friendly_name": LONG}
        states = {
            0: WidgetState(entity=EntityState("sensor.s0", LONG)),
            1: WidgetState(entity=EntityState("sensor.s1", LONG, long_name)),
        }

        assert [w.slot for w in cell_warnings(layout, states)] == [0]

    def test_no_html_widget_no_work(self, monkeypatch) -> None:
        layout = Grid2x2()
        calls: list[object] = []
        monkeypatch.setattr(layout, "cell_documents", calls.append)
        assert cell_warnings(layout, {}) == []
        assert calls == []  # the other widgets weren't rendered again

    @pytest.mark.parametrize("theme", sorted(THEMES))
    def test_the_gallery_fits(self, theme: str) -> None:
        """Every gallery template fits, in every theme: no false positives.

        The themes with a wide face used to push the rings' "486 kcal"
        past the side; it now shrinks a little to fit.
        """
        for stem, entity_id, _ in EXAMPLES:
            source = (EXAMPLES_DIR / f"{stem}.html").read_text()
            layout = fullscreen(source, entity=entity_id, theme=theme)
            warnings = [w.as_dict() for w in cell_warnings(layout, {0: widget_state(entity_id)})]
            assert warnings == [], stem
