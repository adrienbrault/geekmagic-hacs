"""The GeekMagic LLM tools: what MCP clients and Assist edit views with.

On cores with Home Assistant's own "Home Assistant" API (2026.11+), the
tools come from ``llm.async_get_api``, the call the MCP server and a
conversation agent make, so the admin gate, the schemas and the result
type are tested as an agent meets them. Earlier cores offer no AI tools;
the tools' logic is still tested there, on instances made directly.
"""

from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import llm
from homeassistant.setup import async_setup_component

sys.path.insert(0, str(Path(__file__).parents[2]))

from custom_components.geekmagic.ai import API_PROMPT, core_has_home_assistant_api, make_tools
from custom_components.geekmagic.const import DOMAIN
from custom_components.geekmagic.engine import get_engine
from custom_components.geekmagic.store import GeekMagicStore

SHAPES: dict[str, Any] = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "panel_option_shapes.json").read_text()
)

requires_engine = pytest.mark.skipif(get_engine() is None, reason="blitz-py not installed")
needs_core_api = pytest.mark.skipif(
    not core_has_home_assistant_api(), reason='no "Home Assistant" LLM API before 2026.11'
)


def llm_context(user_id: str | None) -> llm.LLMContext:
    """An LLMContext on any core (its fields changed across releases)."""
    values: dict[str, Any] = {
        "platform": "test",
        "context": Context(user_id=user_id),
        "user_prompt": None,
        "language": "en",
        "assistant": "conversation",
        "device_id": None,
    }
    fields = {f.name for f in dataclasses.fields(llm.LLMContext)}
    return llm.LLMContext(**{k: v for k, v in values.items() if k in fields})


def _data(result: Any) -> dict[str, Any]:
    """A tool result's payload (``ToolResult`` on newer cores, a dict before)."""
    return result.data if hasattr(result, "data") else result


@dataclasses.dataclass
class Agent:
    """What an agent calls the tools with."""

    hass: HomeAssistant
    tools: list[llm.Tool]
    llm_context: llm.LLMContext
    prompt: str
    custom_serializer: Any = None


@pytest.fixture
async def store(hass: HomeAssistant) -> GeekMagicStore:
    store = GeekMagicStore(hass)
    await store.async_load()
    hass.data.setdefault(DOMAIN, {})["store"] = store
    hass.states.async_set(
        "sensor.temp", "21.5", {"friendly_name": "Room", "unit_of_measurement": "°C"}
    )
    hass.states.async_set("sensor.humidity", "48", {"friendly_name": "Humidity"})
    hass.states.async_set("sensor.broken", "unavailable", {"friendly_name": "Broken"})
    hass.states.async_set("light.kitchen", "on", {"friendly_name": "Kitchen"})
    hass.states.async_set("binary_sensor.door", "off", {"friendly_name": "Door"})
    hass.states.async_set("weather.home", "sunny", {"friendly_name": "Home"})
    hass.states.async_set("camera.front", "idle", {"friendly_name": "Front"})
    hass.states.async_set("climate.hvac", "heat", {"friendly_name": "HVAC"})
    hass.states.async_set("media_player.tv", "playing", {"friendly_name": "TV"})
    return store


async def get_api(hass: HomeAssistant, user_id: str | None) -> llm.APIInstance:
    """Core's "Home Assistant" API, as an agent of ``user_id`` gets it."""
    hass.config.components.add(DOMAIN)  # so the llm integration finds llm.py
    assert await async_setup_component(hass, "llm", {})
    api_id = llm.LLM_API_HOME_ASSISTANT  # ty: ignore[missing-attribute]
    return await llm.async_get_api(hass, api_id, llm_context(user_id))


@pytest.fixture
async def api(hass: HomeAssistant, store: GeekMagicStore, hass_admin_user) -> Agent:
    if not core_has_home_assistant_api():
        return Agent(hass, make_tools(), llm_context(hass_admin_user.id), API_PROMPT)
    instance = await get_api(hass, hass_admin_user.id)
    return Agent(
        hass,
        instance.tools,
        instance.llm_context,
        instance.api_prompt,
        instance.custom_serializer,
    )


async def call(api: Agent, name: str, /, **args: Any) -> dict[str, Any]:
    """Call a tool as an agent does: schema first, then the tool.

    Not through ``APIInstance.async_call_tool``: that only adds a
    conversation trace entry, and importing the conversation integration
    needs its requirements (hassil...), which change with every core.
    """
    tool = next(t for t in api.tools if t.name == name)
    tool_input = llm.ToolInput(tool_name=name, tool_args=tool.parameters(dict(args)))
    return _data(await tool.async_call(api.hass, tool_input, api.llm_context))


TEMPLATE = (
    "<div class='cell'><div class='t-label'>{{ name }}</div>"
    "<div class='t-hero'>{{ state }}{{ unit }}</div></div>"
)


async def html_view(store: GeekMagicStore, html: str = TEMPLATE, **options: Any) -> str:
    return await store.async_create_view(
        name="V",
        layout="grid_2x2",
        widgets=[
            {
                "type": "html",
                "slot": 0,
                "options": {"html": html, "entity_id": "sensor.temp", **options},
            },
            {"type": "clock", "slot": 1, "label": "Now", "options": {"legacy": 1}},
        ],
    )


ANIMATED = (
    "<style>@keyframes spin { to { transform: rotate(360deg); } }"
    ".s { width: 60px; height: 20px; background: var(--primary); "
    "animation: spin 1.6s linear infinite; }</style><div class='cell'><div class='s'></div></div>"
)
