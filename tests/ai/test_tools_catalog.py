"""``geekmagic__get_catalog``: everything an agent needs before it writes."""

from __future__ import annotations

import json

from jinja2.sandbox import SandboxedEnvironment

from custom_components.geekmagic.const import LAYOUT_CUSTOM, LAYOUT_SLOT_COUNTS
from custom_components.geekmagic.widgets import WIDGET_TYPE_SCHEMAS
from custom_components.geekmagic.widgets.html import template_names

from .conftest import Agent, call


async def test_catalog_lists_everything(api: Agent) -> None:
    catalog = await call(api, "geekmagic__get_catalog")
    json.dumps(catalog)
    assert set(catalog["widget_types"]) == set(WIDGET_TYPE_SCHEMAS)
    assert set(catalog["layouts"]) == set(LAYOUT_SLOT_COUNTS) | {LAYOUT_CUSTOM}
    for layout_id, layout in catalog["layouts"].items():
        if layout_id == LAYOUT_CUSTOM:
            assert "description" in layout
        else:
            assert len(layout["slots"]) == LAYOUT_SLOT_COUNTS[layout_id]
    assert catalog["layouts"]["fullscreen"]["slots"] == [[0, 0, 240, 240]]
    # Where each slot is, not only its size: these two differ only by position
    bl, br = (catalog["layouts"][f"hero_corner_{c}"]["slots"] for c in ("bl", "br"))
    assert [s[2:] for s in bl] == [s[2:] for s in br]
    assert bl != br
    # One entity field: html and text read theirs from entity_id, not an option
    html = catalog["widget_types"]["html"]
    assert "entity_id" in html
    assert "entity_id" not in {o["key"] for o in html["options"]}
    gauge = {o["key"]: o for o in catalog["widget_types"]["gauge"]["options"]}
    assert gauge["style"]["options"] == ["bar", "ring", "arc"]
    assert "row_fields" in gauge["color_thresholds"]


async def test_catalog_documents_html_templates(api: Agent) -> None:
    """Every name a template can use is in the reference agents read."""
    catalog = await call(api, "geekmagic__get_catalog")
    reference = json.dumps(catalog["widget_types"]["html"]["template"])
    for name in template_names() - set(SandboxedEnvironment().globals):
        assert name in reference, name
    assert catalog["widget_types"]["gauge"]["needs_numeric_entity"] is True
    assert "needs_numeric_entity" not in catalog["widget_types"]["chart"]  # on/off charts too
