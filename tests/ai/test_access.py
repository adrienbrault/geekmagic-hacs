"""Who gets the tools: core's "Home Assistant" API, the admin check, MCP hints.

``ai/__init__`` (making and registering the tools), ``llm.py`` (the
platform that offers them) and ``tools/base`` (the per-call admin
check, the hints, the result type).
"""

from __future__ import annotations

import json

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import llm
from homeassistant.setup import async_setup_component

from custom_components.geekmagic.ai import (
    API_PROMPT,
    async_setup_render_view,
    core_has_home_assistant_api,
)
from custom_components.geekmagic.const import DOMAIN
from custom_components.geekmagic.store import GeekMagicStore

from .conftest import Agent, get_api, llm_context, needs_core_api

READ_ONLY_TOOLS = {
    "geekmagic__get_catalog",
    "geekmagic__get_views",
    "geekmagic__find_entities",
    "geekmagic__render_view",
    "geekmagic__eval_template",
}
ALL_TOOLS = READ_ONLY_TOOLS | {
    "geekmagic__create_view",
    "geekmagic__duplicate_view",
    "geekmagic__update_view",
    "geekmagic__set_widget",
    "geekmagic__edit_widget",
    "geekmagic__clear_widget",
    "geekmagic__delete_view",
    "geekmagic__assign_views",
    "geekmagic__set_view_overrides",
    "geekmagic__show_view",
}


@needs_core_api
async def test_admin_gets_every_tool(api: Agent) -> None:
    geekmagic = {tool.name for tool in api.tools if tool.name.startswith("geekmagic__")}
    assert geekmagic == ALL_TOOLS
    assert API_PROMPT in api.prompt


@needs_core_api
@pytest.mark.parametrize("user", ["read_only", "none"])
async def test_only_admins_get_tools(
    hass: HomeAssistant, store: GeekMagicStore, hass_read_only_user, user: str
) -> None:
    """Core's "Home Assistant" API refuses anyone else: no user is a voice satellite."""
    user_id = hass_read_only_user.id if user == "read_only" else None
    with pytest.raises(Unauthorized):
        await get_api(hass, user_id)


async def test_only_in_the_home_assistant_api(hass: HomeAssistant, store: GeekMagicStore) -> None:
    """Not in Assist's API, bounded by exposed entities: these configure displays.

    Nor anywhere on cores without the "Home Assistant" API: 2026.8-2026.10
    load the platform all the same.
    """
    from custom_components.geekmagic.llm import async_get_tools

    assert async_get_tools(hass, llm_context(None), "assist") is None
    if not core_has_home_assistant_api():
        assert async_get_tools(hass, llm_context(None), "homeassistant") is None


async def test_tool_refuses_a_non_admin_caller(
    hass: HomeAssistant, api: Agent, hass_read_only_user
) -> None:
    """Each call checks again: an instance must not outlive its user's rights."""
    tool = next(t for t in api.tools if t.name == "geekmagic__get_views")
    with pytest.raises(HomeAssistantError, match="administrator"):
        await tool.async_call(
            hass,
            llm.ToolInput(tool_name=tool.name, tool_args={}),
            llm_context(hass_read_only_user.id),
        )


@pytest.mark.skipif(not hasattr(llm, "ToolAnnotations"), reason="no MCP hints on this core")
async def test_mcp_hints(api: Agent) -> None:
    """The MCP Server's read-only mode keeps exactly the tools that change nothing.

    Clients confirm destructive calls: those that change or drop what is
    there, not those that only add (a view) or switch the screen.
    """
    tools = {tool.name: tool for tool in api.tools if tool.name in ALL_TOOLS}
    hints = {name: tool.annotations for name, tool in tools.items()}  # ty: ignore[missing-attribute]
    assert {name for name, hint in hints.items() if hint.read_only} == READ_ONLY_TOOLS
    assert {name for name, hint in hints.items() if hint.destructive} == {
        "geekmagic__update_view",
        "geekmagic__set_widget",
        "geekmagic__edit_widget",
        "geekmagic__clear_widget",
        "geekmagic__delete_view",
        "geekmagic__assign_views",
        "geekmagic__set_view_overrides",
    }
    assert {name for name, hint in hints.items() if not hint.idempotent} == {
        "geekmagic__create_view",
        "geekmagic__duplicate_view",
        "geekmagic__edit_widget",
        "geekmagic__delete_view",
    }
    assert not any(hint.open_world for hint in hints.values())
    for tool in tools.values():
        assert tool.title  # ty: ignore[missing-attribute]
        assert tool.integration == DOMAIN  # ty: ignore[missing-attribute]


async def test_registering_twice_is_harmless(hass: HomeAssistant, store: GeekMagicStore) -> None:
    assert await async_setup_component(hass, "http", {})
    async_setup_render_view(hass)
    async_setup_render_view(hass)


async def test_schemas_convert_for_agents(api: Agent) -> None:
    """Every tool's parameters become a JSON schema, as agents and MCP send them."""
    try:
        from probatio import to_openapi as convert  # ty: ignore[import-not-found]
    except ImportError:
        from voluptuous_openapi import convert
    for tool in api.tools:
        schema = convert(tool.parameters, custom_serializer=api.custom_serializer)
        assert schema["type"] == "object", tool.name
        json.dumps(schema)
