"""What a write accepts and refuses: never a value the panel saves, every problem."""

from __future__ import annotations

import json
from typing import Any

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.geekmagic.store import GeekMagicStore
from custom_components.geekmagic.widgets import WIDGET_TYPE_SCHEMAS

from .conftest import SHAPES, Agent, call, html_view


@pytest.mark.parametrize("widget_type", ["html", "text"])
async def test_one_entity_field(api: Agent, store: GeekMagicStore, widget_type: str) -> None:
    """html and text keep their entity in their Entity option, which the panel edits."""
    view_id = await store.async_create_view(name="V", layout="grid_2x2")
    for slot, args in enumerate(
        [
            {"entity_id": "sensor.temp"},
            {"options": {"entity_id": "sensor.temp"}},
            {"entity_id": "sensor.temp", "options": {"entity_id": "sensor.temp"}},
        ]
    ):
        result = await call(
            api, "geekmagic__set_widget", view=view_id, slot=slot, type=widget_type, **args
        )
        stored = store.views[view_id]["widgets"][slot]
        assert stored == {
            "type": widget_type,
            "slot": slot,
            "options": {"entity_id": "sensor.temp"},
        }
        assert result["slots"][slot]["entity_id"] == "sensor.temp"

    with pytest.raises(HomeAssistantError, match="give the entity once, as entity_id"):
        await call(
            api, "geekmagic__set_widget", view=view_id, slot=3, type=widget_type,
            entity_id="sensor.temp", options={"entity_id": "sensor.humidity"},
        )  # fmt: skip


async def test_set_widget_reports_every_problem(api: Agent, store: GeekMagicStore) -> None:
    view_id = await store.async_create_view(name="V", layout="grid_2x2")
    with pytest.raises(HomeAssistantError) as err:
        await call(
            api,
            "geekmagic__set_widget",
            view=view_id,
            slot=7,
            type="gauge",
            entity_id="sensor.nope",
            options={"style": "donut", "colour": "red", "precision": 9, "show_value": "yes"},
        )
    message = str(err.value)
    assert "slots 0 to 3" in message
    assert "sensor.nope does not exist" in message
    assert "'donut'" in message
    assert "not an option of gauge" in message
    assert "between 0 and 5" in message
    assert store.views[view_id]["widgets"] == []  # nothing saved


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ({"type": "sparkles"}, "unknown widget type 'sparkles'. Types: camera,"),
        ({"type": "entity"}, "needs an entity"),
        ({"type": "weather", "entity_id": "sensor.temp"}, "domains weather"),
        ({"type": "text", "color": "red"}, "#rrggbb"),
        ({"type": "entity", "entity_id": "sensor.temp", "options": {"icon": "bulb"}}, "mdi:"),
        (
            {"type": "status_list", "options": {"entities": [{"entity_id": "x.y", "z": 1}]}},
            "unknown field 'z'",
        ),
    ],
)
async def test_set_widget_rejects(
    api: Agent, store: GeekMagicStore, args: dict[str, Any], expected: str
) -> None:
    view_id = await store.async_create_view(name="V")
    with pytest.raises(HomeAssistantError, match=expected):
        await call(api, "geekmagic__set_widget", view=view_id, slot=0, **args)


def _panel_value(spec: dict[str, Any]) -> Any:
    """The value the panel would save for this option."""
    kind = spec["type"]
    if kind == "select":
        return spec["options"][-1]
    if kind == "boolean":
        return not spec.get("default", False)
    if kind == "number":
        return spec.get("min", spec.get("default", 1))
    if kind in ("text", "textarea"):
        return "x"
    if kind == "entity":
        return "sensor.temp"
    return SHAPES[kind]


@pytest.mark.parametrize("widget_type", sorted(WIDGET_TYPE_SCHEMAS))
async def test_accepts_everything_the_panel_saves(
    api: Agent, store: GeekMagicStore, widget_type: str
) -> None:
    """The validator must never refuse a value the panel itself saves."""
    schema = WIDGET_TYPE_SCHEMAS[widget_type]
    entity = {
        "camera": "camera.front",
        "climate": "climate.hvac",
        "media_player": "media_player.tv",
        "sensor": "sensor.temp",
        "weather": "weather.home",
    }[(schema.get("entity_domains") or ["sensor"])[0]]
    options = {spec["key"]: _panel_value(spec) for spec in schema["options"]}
    view_id = await store.async_create_view(name="V")
    result = await call(
        api,
        "geekmagic__set_widget",
        view=view_id,
        slot=0,
        type=widget_type,
        entity_id=entity,
        options=options,
    )
    # ... nor report a problem with one
    assert "problems" not in result["slots"][0]
    stored = store.views[view_id]["widgets"][0]
    # The panel's blank "Add" rows are dropped; everything else is kept as is
    for key, value in options.items():
        if isinstance(value, list) and value and isinstance(value[0], dict):
            assert stored["options"][key] == [r for r in value if r.get("entity_id") != ""]
        else:
            assert stored["options"][key] == value


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ({"html_edits": [{"old": "nowhere", "new": "x"}]}, "old occurs 0 times"),
        ({"html_edits": [{"old": "div", "new": "p"}]}, "old occurs 6 times"),
        (
            {"html_edits": [{"old": "t-hero", "new": "a"}, {"old": "t-hero", "new": "b"}]},
            r"html_edits\[1\]: old occurs 0 times",
        ),
        ({"html_edits": [{"old": "{{ state }}", "new": "{{ state"}]}, "template syntax error"),
        (
            {"options": {"html": "<p></p>"}, "html_edits": [{"old": "t-hero", "new": "x"}]},
            "not both",
        ),
        ({"options": {"colour": "red"}}, "not an option of html"),
        ({"slot": 2, "label": "x"}, "slot 2 is empty: put a widget there"),
        ({"slot": 1, "html_edits": [{"old": "a", "new": "b"}]}, "no html template to edit"),
        ({"html_edits": [{"old": "div", "new": "div"}]}, "old and new are the same"),
    ],
)
async def test_edit_widget_refuses(
    api: Agent, store: GeekMagicStore, args: dict[str, Any], expected: str
) -> None:
    view_id = await html_view(store)
    before = json.dumps(store.views[view_id])
    with pytest.raises(HomeAssistantError, match=expected):
        await call(api, "geekmagic__edit_widget", view=view_id, **{"slot": 0, **args})
    assert json.dumps(store.views[view_id]) == before  # nothing saved


async def test_options_must_be_an_object(api: Agent, store: GeekMagicStore) -> None:
    """Options sent as a JSON string get an error a model can act on, not a crash."""
    with pytest.raises(HomeAssistantError, match=r"widgets\[0\]\.options: expected an object"):
        await call(
            api, "geekmagic__create_view", name="Desk",
            widgets=[{"slot": 0, "type": "html", "options": '{"html": "<b>hi</b>"}'}],
        )  # fmt: skip
    view_id = await html_view(store)
    with pytest.raises(HomeAssistantError, match=r"edit_widgets\[0\]\.options: expected an object"):
        await call(
            api, "geekmagic__render_view", view=view_id,
            edit_widgets=[{"slot": 0, "options": "{}"}],
        )  # fmt: skip
