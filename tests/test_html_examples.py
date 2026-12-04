"""The HTML widget gallery in docs/html-widget.md stays honest.

Each template in scripts/html_examples/ is rendered into samples/html/
by scripts/generate_html_samples.py and shown in the doc next to its
source. These tests keep the three in sync and catch templates that
would work on the mock data but not in a real Home Assistant.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from custom_components.geekmagic.engine import get_engine
from custom_components.geekmagic.htmldoc import CellContext, build_cell_document, render_document
from custom_components.geekmagic.widgets import HtmlWidget, WidgetConfig
from custom_components.geekmagic.widgets.html import _render_template
from custom_components.geekmagic.widgets.state import EntityState, WidgetState
from custom_components.geekmagic.widgets.theme import DEFAULT_THEME
from scripts.generate_html_samples import (
    EXAMPLE_ENTITIES,
    EXAMPLE_FORECASTS,
    EXAMPLE_HISTORIES,
    EXAMPLE_PICTURES,
    EXAMPLES,
    EXAMPLES_DIR,
    NOW,
)

DOC = Path(__file__).parent.parent / "docs" / "html-widget.md"
TEMPLATES = sorted(EXAMPLES_DIR.glob("*.html"))

# states(eid) / state_attr(eid, ...) / is_state(eid, ...) and the data
# functions with a VARIABLE instead of a quoted entity id, or history()
# with a non-literal window: the widget only pre-fetches literal
# references, so these read "unknown" (or nothing) in a real Home Assistant.
_NON_LITERAL_REF = re.compile(
    r"""\b(?:states|state_attr|is_state|forecast|history|picture)\(\s*(?!['"])"""
    r"""|\bhistory\(\s*['"][^'"]*['"]\s*,(?!\s*(?:hours\s*=\s*)?[\d.])"""
)


def test_every_template_is_registered() -> None:
    assert sorted(stem for stem, _, _ in EXAMPLES) == sorted(t.stem for t in TEMPLATES)


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.stem)
def test_doc_shows_template_verbatim(template: Path) -> None:
    doc = DOC.read_text()
    assert f"```html\n{template.read_text().strip()}\n```" in doc
    animated = {stem for stem, _, anim in EXAMPLES if anim}
    ext = "gif" if template.stem in animated else "png"
    assert f"samples/html/{template.stem}.{ext}" in doc


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.stem)
def test_template_references_entities_literally(template: Path) -> None:
    assert not _NON_LITERAL_REF.search(template.read_text())


LONG_NAME = "Living room temperature sensor"


def _example_widget(stem: str, entity_id: str) -> HtmlWidget:
    source = (EXAMPLES_DIR / f"{stem}.html").read_text()
    return HtmlWidget(
        WidgetConfig(widget_type="html", slot=0, entity_id=entity_id, options={"html": source})
    )


def _example_state(widget: HtmlWidget, entity_id: str, *, long: bool = False) -> WidgetState:
    """What the coordinator would pre-fetch for ``widget`` from the gallery data.

    ``long``: every entity reads "unavailable" under a long friendly name.
    """
    fetched = {}
    for eid in widget.get_entities():
        if eid not in EXAMPLE_ENTITIES:
            continue
        state, attributes = EXAMPLE_ENTITIES[eid]
        if long:
            state, attributes = "unavailable", {**attributes, "friendly_name": LONG_NAME}
        fetched[eid] = EntityState(eid, state, attributes)
    return WidgetState(
        entity=fetched[entity_id],
        entities=fetched,
        forecasts={e: EXAMPLE_FORECASTS[e] for e in widget.forecast_entities},
        histories={s: EXAMPLE_HISTORIES[s] for s in widget.history_series},
        pictures={e: EXAMPLE_PICTURES[e] for e in widget.picture_entities},
        now=NOW,
    )


@pytest.mark.parametrize(("stem", "entity_id", "animated"), EXAMPLES)
def test_template_renders_with_only_its_declared_entities(
    stem: str, entity_id: str, animated: bool
) -> None:
    """Render with exactly what the coordinator would pre-fetch."""
    widget = _example_widget(stem, entity_id)
    assert set(widget.get_entities()) <= set(EXAMPLE_ENTITIES)
    # Data functions get only what their literal arguments fetch, and the
    # gallery has data for every one of them
    assert set(widget.forecast_entities) <= set(EXAMPLE_FORECASTS)
    assert set(widget.history_series) <= set(EXAMPLE_HISTORIES)
    assert set(widget.picture_entities) <= set(EXAMPLE_PICTURES)

    html = _render_template(widget.html, _example_state(widget, entity_id))

    assert "unknown" not in html


# Paints the 240px cell at half size in the middle of the canvas. Transforms
# don't move layout boxes, so ink outside the middle quarter is something
# the template draws past the cell's edges.
_HALF_SIZE = (
    "<style>body { transform: translate(60px, 60px) scale(0.5); transform-origin: 0 0; }</style>"
)


def _ink_past_the_cell(stem: str, entity_id: str, *, long: bool, css: str = "") -> Image.Image:
    """Mask of the ink the example draws outside its fullscreen cell.

    ``css`` goes after the template, as the template's own `<style>` would.
    """
    widget = _example_widget(stem, entity_id)
    ctx = CellContext(width=240, height=240, theme=DEFAULT_THEME)
    fragment = widget.render_html(ctx, _example_state(widget, entity_id, long=long))
    document = build_cell_document(f"{_HALF_SIZE}{fragment}<style>{css}</style>", DEFAULT_THEME)
    img = render_document(document, 240, 240)
    assert img is not None
    mask = img.getchannel("A").point(lambda alpha: 255 if alpha > 32 else 0)
    mask.paste(0, (60, 60, 180, 180))
    return mask


@pytest.mark.skipif(get_engine() is None, reason="blitz-py not installed")
@pytest.mark.parametrize(("stem", "entity_id", "animated"), EXAMPLES)
def test_long_states_stay_inside_the_cell(stem: str, entity_id: str, animated: bool) -> None:
    """Every entity "unavailable" under a long name draws nothing new past the
    cell's edges (glows and shadows that already reach past them may stay)."""
    usual = _ink_past_the_cell(stem, entity_id, long=False)
    long = _ink_past_the_cell(stem, entity_id, long=True)
    assert ImageChops.subtract(long, usual).getbbox() is None


@pytest.mark.skipif(get_engine() is None, reason="blitz-py not installed")
def test_long_states_overflow_without_text_fitting() -> None:
    """The check above sees overflow: without the default, the activity rings'
    "unavailable kcal" runs past the cell."""
    entity_id = next(eid for stem, eid, _ in EXAMPLES if stem == "activity_rings")
    usual = _ink_past_the_cell("activity_rings", entity_id, long=False)
    opted_out = _ink_past_the_cell(
        "activity_rings",
        entity_id,
        long=True,
        css=":root { --text-shrink: none; }",
    )
    assert ImageChops.subtract(opted_out, usual).getbbox() is not None
