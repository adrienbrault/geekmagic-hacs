"""Listing, creating, copying, changing and deleting views."""

from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.geekmagic.const import DOMAIN
from custom_components.geekmagic.store import GeekMagicStore

from .conftest import Agent, call


async def test_get_views_lists_displays_loaded_or_not(hass: HomeAssistant, api: Agent) -> None:
    entry = MockConfigEntry(domain=DOMAIN, title="Desk", options={"assigned_views": ["v1"]})
    entry.add_to_hass(hass)
    result = await call(api, "geekmagic__get_views")
    assert result["displays"] == [
        {
            "display_id": entry.entry_id,
            "name": "Desk",
            "online": False,
            "width": 240,
            "height": 240,
            "assigned_views": ["v1"],
            "skipped_views": [],
            "current_view_id": None,
            "cycle_seconds": 0,
            "animations": False,
        }
    ]


async def test_create_view_with_its_widgets(api: Agent, store: GeekMagicStore) -> None:
    created = await call(
        api,
        "geekmagic__create_view",
        name="Desk",
        layout="grid_2x2",
        widgets=[
            {"slot": 1, "type": "gauge", "entity_id": "sensor.temp", "options": {"max": 40}},
            {"slot": 0, "type": "clock"},
        ],
    )
    view = store.get_view(created["view_id"])
    assert view is not None
    assert [w["slot"] for w in view["widgets"]] == [0, 1]
    assert [s.get("type") for s in created["slots"]] == ["clock", "gauge", None, None]

    # All or nothing: every problem, prefixed by its widget
    with pytest.raises(HomeAssistantError) as err:
        await call(
            api,
            "geekmagic__create_view",
            name="Broken",
            widgets=[
                {"slot": 0, "type": "clock"},
                {"slot": 0, "type": "text"},
                {"slot": 1, "type": "gauge", "entity_id": "sensor.nope"},
            ],
        )
    message = str(err.value)
    assert message.startswith("View not created")
    assert "widgets[1].slot: slot 0 has two widgets" in message
    assert "widgets[2].entity_id: entity sensor.nope does not exist" in message
    assert [v["name"] for v in store.views.values()] == ["Desk"]


async def test_update_view_validates_and_reports_hidden_widgets(
    api: Agent, store: GeekMagicStore
) -> None:
    view_id = await store.async_create_view(
        name="V",
        layout="grid_2x2",
        widgets=[{"type": "clock", "slot": 0}, {"type": "text", "slot": 3, "label": "x"}],
    )
    with pytest.raises(HomeAssistantError, match="layout: one of"):
        await call(api, "geekmagic__update_view", view=view_id, layout="grid_9x9")

    result = await call(api, "geekmagic__update_view", view=view_id, layout="split_vertical")
    assert result["layout"] == "split_vertical"
    assert result["hidden_widgets"]["widgets"] == [{"type": "text", "slot": 3, "label": "x"}]


async def test_duplicate_view_leaves_the_original_alone(api: Agent, store: GeekMagicStore) -> None:
    source_id = await store.async_create_view(
        name="Desk", layout="split_vertical", theme="night", widgets=[{"type": "clock", "slot": 0}]
    )
    copy = await call(api, "geekmagic__duplicate_view", view="desk")
    assert copy["view_id"] != source_id
    assert copy["name"] == "Desk (Copy)"
    assert (copy["layout"], copy["theme"]) == ("split_vertical", "night")
    assert copy["slots"][0]["type"] == "clock"

    await call(api, "geekmagic__set_widget", view=copy["view_id"], slot=0, type="text", label="x")
    source = store.get_view(source_id)
    assert source is not None
    assert source["widgets"] == [{"type": "clock", "slot": 0}]

    named = await call(api, "geekmagic__duplicate_view", view=source_id, name="Desk v2")
    assert named["name"] == "Desk v2"
    with pytest.raises(HomeAssistantError, match='No view "nope"'):
        await call(api, "geekmagic__duplicate_view", view="nope")


async def test_delete_view_only_when_no_display_has_it(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore
) -> None:
    shown = await store.async_create_view(name="Shown")
    scratch = await store.async_create_view(name="Scratch")
    MockConfigEntry(domain=DOMAIN, title="Desk", options={"assigned_views": [shown]}).add_to_hass(
        hass
    )
    with pytest.raises(HomeAssistantError, match='"Shown" is assigned to Desk: take it off'):
        await call(api, "geekmagic__delete_view", view="Shown")
    assert await call(api, "geekmagic__delete_view", view="scratch") == {
        "deleted": scratch,
        "name": "Scratch",
    }
    assert set(store.views) == {shown}
