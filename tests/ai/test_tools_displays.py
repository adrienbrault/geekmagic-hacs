"""Assigning views to a display and switching it to one."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.geekmagic.ai.tools.displays import _showing_note
from custom_components.geekmagic.const import CONF_VIEW_OVERRIDES, DOMAIN
from custom_components.geekmagic.store import GeekMagicStore

from .conftest import ANIMATED, Agent, call


async def test_assign_views_by_name(hass: HomeAssistant, api: Agent, store: GeekMagicStore) -> None:
    entry = MockConfigEntry(domain=DOMAIN, title="Desk", options={"other": 1})
    entry.add_to_hass(hass)
    view_id = await store.async_create_view(name="Weather")
    result = await call(api, "geekmagic__assign_views", display="desk", views=["weather"])
    assert result["assigned_views"] == [{"view_id": view_id, "name": "Weather"}]
    assert entry.options == {"other": 1, "assigned_views": [view_id], "skipped_views": []}

    with pytest.raises(HomeAssistantError, match='No view "nope"'):
        await call(api, "geekmagic__assign_views", display="desk", views=["nope"])


async def test_show_view_needs_a_connected_display(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore
) -> None:
    MockConfigEntry(domain=DOMAIN, title="Desk").add_to_hass(hass)
    view_id = await store.async_create_view(name="V")
    with pytest.raises(HomeAssistantError, match="isn't connected"):
        await call(api, "geekmagic__show_view", display="Desk", view=view_id)


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({"assigned_views": ["a", "b"], "screen_cycle_interval": 30},
         "on screen now for 30 s, then it cycles on through its 2 views"),
        ({"assigned_views": ["a"], "screen_cycle_interval": 30},
         "on screen now, until something else is shown (it doesn't cycle)"),
        ({"assigned_views": ["a", "b"]},
         "on screen now, until something else is shown (it doesn't cycle)"),
        ({"assigned_views": ["a", "b"], "skipped_views": ["b"], "screen_cycle_interval": 30},
         "on screen now, until something else is shown (it doesn't cycle)"),
        ({"assigned_views": ["a", "b", "c"], "skipped_views": ["a"], "screen_cycle_interval": 30},
         "on screen now for 30 s, then it cycles on through its 2 views (this one is skipped "
         "from View Cycling: it won't come back on its own)"),
    ],
)  # fmt: skip
def test_showing_note(options: dict[str, Any], expected: str) -> None:
    view = {"id": "a", "layout": "fullscreen", "widgets": []}
    assert _showing_note(options, view) == expected
    animated = {
        "id": "a",
        "layout": "fullscreen",
        "widgets": [{"type": "html", "slot": 0, "options": {"html": ANIMATED, "animate": True}}],
    }
    assert _showing_note(options, animated) == (
        f"{expected}; its Animations switch is off, so it shows the view's first frame"
    )
    assert _showing_note({**options, "enable_animations": True}, animated) == expected


async def test_assign_views_adds_removes_and_shows(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore
) -> None:
    first = await store.async_create_view(name="First")
    second = await store.async_create_view(name="Second")
    elsewhere = await store.async_create_view(name="Elsewhere")
    entry = MockConfigEntry(domain=DOMAIN, title="Desk", options={"assigned_views": [first]})
    entry.add_to_hass(hass)

    added = await call(api, "geekmagic__assign_views", display="Desk", add=["second", "first"])
    assert [v["view_id"] for v in added["assigned_views"]] == [first, second]
    removed = await call(api, "geekmagic__assign_views", display="Desk", remove=["First"])
    assert entry.options["assigned_views"] == [second]
    assert removed["assigned_views"] == [{"view_id": second, "name": "Second"}]

    with pytest.raises(HomeAssistantError, match="not both"):
        await call(api, "geekmagic__assign_views", display="Desk", views=[first], add=[first])
    with pytest.raises(HomeAssistantError, match="Give add, remove or views"):
        await call(api, "geekmagic__assign_views", display="Desk", show="Second")
    with pytest.raises(HomeAssistantError, match="isn't in the display's new list"):
        await call(api, "geekmagic__assign_views", display="Desk", add=[first], show=elsewhere)
    with pytest.raises(HomeAssistantError, match="Nothing changed: Desk isn't connected"):
        await call(api, "geekmagic__assign_views", display="Desk", add=[first], show=first)
    assert entry.options["assigned_views"] == [second]  # nothing changed


async def test_assign_views_keeps_skipped_views_to_the_display(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore
) -> None:
    """A view taken off a display isn't skipped any more when it comes back."""
    first = await store.async_create_view(name="First")
    second = await store.async_create_view(name="Second")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Desk",
        options={"assigned_views": [first, second], "skipped_views": [second]},
    )
    entry.add_to_hass(hass)

    views = await call(api, "geekmagic__get_views")
    assert views["displays"][0]["skipped_views"] == [second]
    listed = await call(api, "geekmagic__assign_views", display="Desk", add=[first])
    assert listed["assigned_views"][1] == {"view_id": second, "name": "Second", "skipped": True}

    await call(api, "geekmagic__assign_views", display="Desk", remove=["  second "])
    assert entry.options["skipped_views"] == []
    await call(api, "geekmagic__assign_views", display="Desk", add=["Second"])
    assert entry.options["assigned_views"] == [first, second]
    assert entry.options["skipped_views"] == []


async def test_set_view_overrides_persists_normalizes_and_clears(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore
) -> None:
    view_id = await store.async_create_view(
        name="Shared",
        layout="grid_2x2",
        widgets=[{"type": "entity", "slot": 0, "entity_id": "sensor.temp"}],
    )
    entry = MockConfigEntry(domain=DOMAIN, title="Office", options={"assigned_views": [view_id]})
    entry.add_to_hass(hass)

    coordinator = MagicMock()
    coordinator.device_name = "Office"
    entry.runtime_data = coordinator

    result = await call(
        api,
        "geekmagic__set_view_overrides",
        display="office",
        view="shared",
        overrides={"0": {"entity_id": "  sensor.humidity ", "label": "  Office Hum  "}},
    )
    assert result == {
        "display_id": entry.entry_id,
        "display": "Office",
        "view_id": view_id,
        "view_name": "Shared",
        "overrides": {"0": {"entity_id": "sensor.humidity", "label": "Office Hum"}},
    }
    assert entry.options[CONF_VIEW_OVERRIDES] == {
        view_id: {"0": {"entity_id": "sensor.humidity", "label": "Office Hum"}}
    }
    coordinator.update_options.assert_called_once_with(dict(entry.options))
    coordinator.async_notify_options_changed.assert_called_once_with()

    coordinator.reset_mock()
    cleared = await call(
        api,
        "geekmagic__set_view_overrides",
        display="Office",
        view=view_id,
        overrides={},
    )
    assert cleared["overrides"] == {}
    assert CONF_VIEW_OVERRIDES not in entry.options
    coordinator.update_options.assert_called_once_with(dict(entry.options))
    coordinator.async_notify_options_changed.assert_called_once_with()


async def test_set_view_overrides_rejects_invalid_inputs(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore
) -> None:
    view_id = await store.async_create_view(name="Shared", layout="grid_2x2")
    unassigned = await store.async_create_view(name="Other", layout="grid_2x2")
    entry = MockConfigEntry(domain=DOMAIN, title="Desk", options={"assigned_views": [view_id]})
    entry.add_to_hass(hass)

    with pytest.raises(HomeAssistantError, match="not assigned"):
        await call(
            api,
            "geekmagic__set_view_overrides",
            display="Desk",
            view=unassigned,
            overrides={"0": {"label": "X"}},
        )

    with pytest.raises(HomeAssistantError, match="slot must be an integer from 0 to 3"):
        await call(
            api,
            "geekmagic__set_view_overrides",
            display="Desk",
            view=view_id,
            overrides={"4": {"label": "Out of range"}},
        )

    with pytest.raises(HomeAssistantError, match="slot must be an integer from 0 to 3"):
        await call(
            api,
            "geekmagic__set_view_overrides",
            display="Desk",
            view=view_id,
            overrides={"-1": {"label": "Negative"}},
        )

    with pytest.raises(HomeAssistantError, match="unknown key"):
        await call(
            api,
            "geekmagic__set_view_overrides",
            display="Desk",
            view=view_id,
            overrides={"0": {"color": "#ff0000"}},
        )

    with pytest.raises(HomeAssistantError, match="expected a string"):
        await call(
            api,
            "geekmagic__set_view_overrides",
            display="Desk",
            view=view_id,
            overrides={"0": {"label": 123}},
        )

    with pytest.raises(HomeAssistantError, match="does not exist"):
        await call(
            api,
            "geekmagic__set_view_overrides",
            display="Desk",
            view=view_id,
            overrides={"0": {"entity_id": "sensor.nope"}},
        )

    assert CONF_VIEW_OVERRIDES not in entry.options
