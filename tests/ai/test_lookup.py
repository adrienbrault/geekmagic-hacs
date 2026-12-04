"""Finding views and displays by id or name."""

from __future__ import annotations

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.geekmagic.store import GeekMagicStore

from .conftest import Agent, call


async def test_an_ambiguous_name_lists_only_its_views(api: Agent, store: GeekMagicStore) -> None:
    other = await store.async_create_view(name="Weather")
    first = await store.async_create_view(name="Desk", widgets=[{"type": "clock", "slot": 0}])
    second = await store.async_create_view(name="desk", layout="split_vertical")
    with pytest.raises(HomeAssistantError, match='Several views are named "Desk"') as err:
        await call(api, "geekmagic__render_view", view="Desk")
    assert f"{first} (grid_2x2, widgets: 1)" in str(err.value)
    assert f"{second} (split_vertical, widgets: 0)" in str(err.value)
    assert other not in str(err.value)
