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
import re
import sys
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import llm
from homeassistant.setup import async_setup_component
from jinja2.sandbox import SandboxedEnvironment
from pytest_homeassistant_custom_component.common import MockConfigEntry

sys.path.insert(0, str(Path(__file__).parent.parent))

from custom_components.geekmagic.ai import (
    API_PROMPT,
    async_setup_render_view,
    core_has_home_assistant_api,
    make_tools,
)
from custom_components.geekmagic.ai.render import DATA_RENDERS, Rendered
from custom_components.geekmagic.ai.report import _animation_report
from custom_components.geekmagic.ai.tools.displays import _showing_note
from custom_components.geekmagic.const import DOMAIN, LAYOUT_SLOT_COUNTS
from custom_components.geekmagic.engine import get_engine
from custom_components.geekmagic.store import GeekMagicStore
from custom_components.geekmagic.widgets import WIDGET_TYPE_SCHEMAS
from custom_components.geekmagic.widgets.clock import ClockWidget
from custom_components.geekmagic.widgets.html import template_names

SHAPES: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "panel_option_shapes.json").read_text()
)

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
    "geekmagic__show_view",
}

requires_engine = pytest.mark.skipif(get_engine() is None, reason="blitz-py not installed")
needs_core_api = pytest.mark.skipif(
    not core_has_home_assistant_api(), reason='no "Home Assistant" LLM API before 2026.11'
)


def _llm_context(user_id: str | None) -> llm.LLMContext:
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


async def _get_api(hass: HomeAssistant, user_id: str | None) -> llm.APIInstance:
    """Core's "Home Assistant" API, as an agent of ``user_id`` gets it."""
    hass.config.components.add(DOMAIN)  # so the llm integration finds llm.py
    assert await async_setup_component(hass, "llm", {})
    api_id = llm.LLM_API_HOME_ASSISTANT  # ty: ignore[missing-attribute]
    return await llm.async_get_api(hass, api_id, _llm_context(user_id))


@pytest.fixture
async def api(hass: HomeAssistant, store: GeekMagicStore, hass_admin_user) -> Agent:
    if not core_has_home_assistant_api():
        return Agent(hass, make_tools(), _llm_context(hass_admin_user.id), API_PROMPT)
    instance = await _get_api(hass, hass_admin_user.id)
    return Agent(
        hass,
        instance.tools,
        instance.llm_context,
        instance.api_prompt,
        instance.custom_serializer,
    )


async def _call(api: Agent, name: str, /, **args: Any) -> dict[str, Any]:
    """Call a tool as an agent does: schema first, then the tool.

    Not through ``APIInstance.async_call_tool``: that only adds a
    conversation trace entry, and importing the conversation integration
    needs its requirements (hassil...), which change with every core.
    """
    tool = next(t for t in api.tools if t.name == name)
    tool_input = llm.ToolInput(tool_name=name, tool_args=tool.parameters(dict(args)))
    return _data(await tool.async_call(api.hass, tool_input, api.llm_context))


# =============================================================================
# Who gets the tools
# =============================================================================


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
        await _get_api(hass, user_id)


async def test_only_in_the_home_assistant_api(hass: HomeAssistant, store: GeekMagicStore) -> None:
    """Not in Assist's API, bounded by exposed entities: these configure displays.

    Nor anywhere on cores without the "Home Assistant" API: 2026.8-2026.10
    load the platform all the same.
    """
    from custom_components.geekmagic.llm import async_get_tools

    assert async_get_tools(hass, _llm_context(None), "assist") is None
    if not core_has_home_assistant_api():
        assert async_get_tools(hass, _llm_context(None), "homeassistant") is None


async def test_tool_refuses_a_non_admin_caller(
    hass: HomeAssistant, api: Agent, hass_read_only_user
) -> None:
    """Each call checks again: an instance must not outlive its user's rights."""
    tool = next(t for t in api.tools if t.name == "geekmagic__get_views")
    with pytest.raises(HomeAssistantError, match="administrator"):
        await tool.async_call(
            hass,
            llm.ToolInput(tool_name=tool.name, tool_args={}),
            _llm_context(hass_read_only_user.id),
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


# =============================================================================
# Reading
# =============================================================================


async def test_catalog_lists_everything(api: Agent) -> None:
    catalog = await _call(api, "geekmagic__get_catalog")
    json.dumps(catalog)
    assert set(catalog["widget_types"]) == set(WIDGET_TYPE_SCHEMAS)
    assert set(catalog["layouts"]) == set(LAYOUT_SLOT_COUNTS)
    for layout_id, layout in catalog["layouts"].items():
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


async def test_find_entities(api: Agent) -> None:
    found = await _call(api, "geekmagic__find_entities", domain="sensor")
    assert [e["entity_id"] for e in found["entities"]] == [
        "sensor.broken",
        "sensor.humidity",
        "sensor.temp",
    ]

    found = await _call(api, "geekmagic__find_entities", query="room")
    assert found["entities"] == [
        {
            "entity_id": "sensor.temp",
            "name": "Room",
            "state": "21.5",
            "unit": "°C",
            "device_class": None,
        }
    ]

    # Word starts rank first: "temp" is in "attempted" too
    hass = api.hass
    hass.states.async_set("sensor.backup_attempted", "x", {"friendly_name": "Backup"})
    found = await _call(api, "geekmagic__find_entities", query="temp")
    assert [e["entity_id"] for e in found["entities"]] == [
        "sensor.temp",
        "sensor.backup_attempted",
    ]

    found = await _call(api, "geekmagic__find_entities", widget_type="weather")
    assert [e["entity_id"] for e in found["entities"]] == ["weather.home"]

    found = await _call(api, "geekmagic__find_entities", limit=1)
    assert len(found["entities"]) == 1
    assert found["total"] > 1


async def test_find_entities_for_a_gauge_reads_numbers(api: Agent) -> None:
    """A gauge on "off" shows no value: only entities that read as numbers."""
    api.hass.states.async_set("sensor.power", "unavailable", {"unit_of_measurement": "W"})
    found = await _call(api, "geekmagic__find_entities", widget_type="gauge")
    assert [e["entity_id"] for e in found["entities"]] == [
        "sensor.humidity",
        "sensor.power",  # unavailable now, but a measurement
        "sensor.temp",
    ]


async def test_find_entities_by_area(api: Agent) -> None:
    """An entity's area (its own, else its device's) is shown and searched."""
    hass = api.hass
    living = ar.async_get(hass).async_create("Living room")
    config_entry = MockConfigEntry(domain="test")
    config_entry.add_to_hass(hass)
    devices = dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={("test", "thermo")}
    )
    devices.async_update_device(device.id, area_id=living.id)
    entry = er.async_get(hass).async_get_or_create(
        "sensor", "test", "thermo", device_id=device.id, suggested_object_id="thermo"
    )
    hass.states.async_set(entry.entity_id, "19", {"friendly_name": "Thermo"})

    found = await _call(api, "geekmagic__find_entities", query="living")
    assert found["entities"] == [
        {
            "entity_id": entry.entity_id,
            "name": "Thermo",
            "state": "19",
            "unit": None,
            "device_class": None,
            "area": "Living room",
            "integration": "test",
        }
    ]


async def test_catalog_documents_html_templates(api: Agent) -> None:
    """Every name a template can use is in the reference agents read."""
    catalog = await _call(api, "geekmagic__get_catalog")
    reference = json.dumps(catalog["widget_types"]["html"]["template"])
    for name in template_names() - set(SandboxedEnvironment().globals):
        assert name in reference, name
    assert catalog["widget_types"]["gauge"]["needs_numeric_entity"] is True
    assert "needs_numeric_entity" not in catalog["widget_types"]["chart"]  # on/off charts too


async def test_get_views_lists_displays_loaded_or_not(hass: HomeAssistant, api: Agent) -> None:
    entry = MockConfigEntry(domain=DOMAIN, title="Desk", options={"assigned_views": ["v1"]})
    entry.add_to_hass(hass)
    result = await _call(api, "geekmagic__get_views")
    assert result["displays"] == [
        {
            "display_id": entry.entry_id,
            "name": "Desk",
            "online": False,
            "assigned_views": ["v1"],
            "current_view_id": None,
            "cycle_seconds": 0,
            "animations": False,
        }
    ]


# =============================================================================
# Writing
# =============================================================================


async def test_build_a_view(api: Agent, store: GeekMagicStore) -> None:
    created = await _call(api, "geekmagic__create_view", name="Desk", layout="split_vertical")
    view_id = created["view_id"]
    assert created["theme"] == "watchos"  # the panel's default for new views
    assert [s["problems"] for s in created["slots"]] == [["empty"], ["empty"]]

    result = await _call(
        api,
        "geekmagic__set_widget",
        view="desk",  # by name, case-insensitive
        slot=0,
        type="gauge",
        entity_id="sensor.temp",
        color="#FF8800",
        options={"style": "ring", "max": 40, "color_thresholds": SHAPES["thresholds"]},
    )
    await _call(api, "geekmagic__set_widget", view=view_id, slot=1, type="clock")

    # Stored exactly as the panel stores it
    view = store.get_view(view_id)
    assert view is not None
    assert view["widgets"] == [
        {
            "type": "gauge",
            "slot": 0,
            "entity_id": "sensor.temp",
            "color": [255, 136, 0],
            "options": {"style": "ring", "max": 40, "color_thresholds": SHAPES["thresholds"]},
        },
        {"type": "clock", "slot": 1},
    ]
    assert "problems" not in result["slots"][0]
    assert result["slots"][0]["color"] == [255, 136, 0]
    assert result["slots"][0]["size"].count("x") == 1
    assert "options" not in result["slots"][0]  # the agent sent them: never echoed

    # Replace, then clear
    await _call(api, "geekmagic__set_widget", view=view_id, slot=0, type="text", label="Hi")
    assert view["widgets"][0] == {"type": "text", "slot": 0, "label": "Hi"}
    cleared = await _call(api, "geekmagic__clear_widget", view=view_id, slot=0)
    assert view["widgets"] == [{"type": "clock", "slot": 1}]
    assert cleared["slots"][0]["problems"] == ["empty"]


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
        result = await _call(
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
        await _call(
            api, "geekmagic__set_widget", view=view_id, slot=3, type=widget_type,
            entity_id="sensor.temp", options={"entity_id": "sensor.humidity"},
        )  # fmt: skip


async def test_set_widget_reports_every_problem(api: Agent, store: GeekMagicStore) -> None:
    view_id = await store.async_create_view(name="V", layout="grid_2x2")
    with pytest.raises(HomeAssistantError) as err:
        await _call(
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
        await _call(api, "geekmagic__set_widget", view=view_id, slot=0, **args)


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
    result = await _call(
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


async def test_update_view_validates_and_reports_hidden_widgets(
    api: Agent, store: GeekMagicStore
) -> None:
    view_id = await store.async_create_view(
        name="V",
        layout="grid_2x2",
        widgets=[{"type": "clock", "slot": 0}, {"type": "text", "slot": 3, "label": "x"}],
    )
    with pytest.raises(HomeAssistantError, match="layout: one of"):
        await _call(api, "geekmagic__update_view", view=view_id, layout="grid_9x9")

    result = await _call(api, "geekmagic__update_view", view=view_id, layout="split_vertical")
    assert result["layout"] == "split_vertical"
    assert result["hidden_widgets"]["widgets"] == [{"type": "text", "slot": 3, "label": "x"}]


async def test_duplicate_view_leaves_the_original_alone(api: Agent, store: GeekMagicStore) -> None:
    source_id = await store.async_create_view(
        name="Desk", layout="split_vertical", theme="night", widgets=[{"type": "clock", "slot": 0}]
    )
    copy = await _call(api, "geekmagic__duplicate_view", view="desk")
    assert copy["view_id"] != source_id
    assert copy["name"] == "Desk (Copy)"
    assert (copy["layout"], copy["theme"]) == ("split_vertical", "night")
    assert copy["slots"][0]["type"] == "clock"

    await _call(api, "geekmagic__set_widget", view=copy["view_id"], slot=0, type="text", label="x")
    source = store.get_view(source_id)
    assert source is not None
    assert source["widgets"] == [{"type": "clock", "slot": 0}]

    named = await _call(api, "geekmagic__duplicate_view", view=source_id, name="Desk v2")
    assert named["name"] == "Desk v2"
    with pytest.raises(HomeAssistantError, match='No view "nope"'):
        await _call(api, "geekmagic__duplicate_view", view="nope")


async def test_an_ambiguous_name_lists_only_its_views(api: Agent, store: GeekMagicStore) -> None:
    other = await store.async_create_view(name="Weather")
    first = await store.async_create_view(name="Desk", widgets=[{"type": "clock", "slot": 0}])
    second = await store.async_create_view(name="desk", layout="split_vertical")
    with pytest.raises(HomeAssistantError, match='Several views are named "Desk"') as err:
        await _call(api, "geekmagic__render_view", view="Desk")
    assert f"{first} (grid_2x2, widgets: 1)" in str(err.value)
    assert f"{second} (split_vertical, widgets: 0)" in str(err.value)
    assert other not in str(err.value)


async def test_assign_views_by_name(hass: HomeAssistant, api: Agent, store: GeekMagicStore) -> None:
    entry = MockConfigEntry(domain=DOMAIN, title="Desk", options={"other": 1})
    entry.add_to_hass(hass)
    view_id = await store.async_create_view(name="Weather")
    result = await _call(api, "geekmagic__assign_views", display="desk", views=["weather"])
    assert result["assigned_views"] == [{"view_id": view_id, "name": "Weather"}]
    assert entry.options == {"other": 1, "assigned_views": [view_id]}

    with pytest.raises(HomeAssistantError, match='No view "nope"'):
        await _call(api, "geekmagic__assign_views", display="desk", views=["nope"])


async def test_show_view_needs_a_connected_display(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore
) -> None:
    MockConfigEntry(domain=DOMAIN, title="Desk").add_to_hass(hass)
    view_id = await store.async_create_view(name="V")
    with pytest.raises(HomeAssistantError, match="isn't connected"):
        await _call(api, "geekmagic__show_view", display="Desk", view=view_id)


# =============================================================================
# Rendering
# =============================================================================


async def test_render_reports_problems(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore
) -> None:
    view_id = await store.async_create_view(
        name="V",
        layout="grid_2x2",
        widgets=[
            {"type": "entity", "slot": 0, "entity_id": "sensor.gone"},
            {"type": "entity", "slot": 1, "entity_id": "sensor.broken"},
            {"type": "entity", "slot": 2, "entity_id": "sensor.temp"},
        ],
    )
    result = await _call(api, "geekmagic__render_view", view=view_id)
    problems = {s["slot"]: s.get("problems") for s in result["slots"]}
    assert problems == {
        0: ["sensor.gone does not exist"],
        1: ["sensor.broken is unavailable"],
        2: None,
        3: ["empty"],
    }
    assert "render_error" not in result


async def test_report_flags_stored_options_a_widget_cannot_use(
    api: Agent, store: GeekMagicStore
) -> None:
    """Saved before (by hand, an older panel, a bootstrap): only what can't take effect."""
    view_id = await store.async_create_view(
        name="V",
        layout="grid_2x2",
        widgets=[
            {
                "type": "candlestick",
                "slot": 0,
                "entity_id": "sensor.temp",
                "options": {"candle_interval": "5 minutes", "candle_count": 12},
            },
            {
                "type": "gauge",
                "slot": 1,
                "entity_id": "binary_sensor.door",
                "options": {"stale": 1, "style": ""},
            },
            # Older row shapes the widget still reads
            {
                "type": "status_list",
                "slot": 2,
                "options": {"entities": ["light.kitchen", ["sensor.temp", "Room"]]},
            },
            {"type": "gauge", "slot": 3, "entity_id": "sensor.temp", "options": {"max": "40"}},
        ],
    )
    result = await _call(api, "geekmagic__render_view", view=view_id)
    problems = {s["slot"]: s.get("problems") for s in result["slots"]}
    assert problems == {
        0: ["options.candle_interval: '5 minutes' is not one of ['1 hour', '4 hours', '1 day']"],
        1: [
            "options.stale: not an option of gauge",
            "binary_sensor.door is 'off', not a number: a gauge shows no value",
        ],
        2: None,
        # The gauge fails on it, and the render says so
        3: [
            "options.max: '40' is not a number",
            "the widget failed to render: TypeError: "
            "unsupported operand type(s) for -: 'str' and 'int'",
        ],
    }


async def test_html_templates_are_checked(api: Agent, store: GeekMagicStore) -> None:
    """Before the render (syntax, unknown names) and by it (what broke)."""
    view_id = await store.async_create_view(name="V", layout="grid_2x2")
    with pytest.raises(HomeAssistantError, match=r"options\.html: template syntax error on line 1"):
        await _call(
            api, "geekmagic__set_widget", view=view_id, slot=0, type="html",
            options={"html": "{{ oops"},
        )  # fmt: skip

    # Home Assistant's template extensions, and guessed names, don't exist here
    broken = "{% if is_number(states('sensor.temp')) %}{{ value }}{% endif %}"
    result = await _call(
        api, "geekmagic__set_widget", view=view_id, slot=0, type="html", options={"html": broken}
    )
    unknown = (
        "the template uses names that don't exist here: is_number, value "
        "(see the html widget's template reference in the catalog)"
    )
    # The write renders: what the template does to the cell comes with it
    assert result["slots"][0]["problems"] == [
        unknown,
        "template error: UndefinedError: 'is_number' is undefined",
    ]
    # Names the template sets itself are its own, even in a branch
    own = "{% if unit %}{% set hi = 1 %}{% endif %}{% for d in [1] %}{{ d }}{% endfor %}{{ hi }}"
    result = await _call(
        api, "geekmagic__set_widget", view=view_id, slot=1, type="html", options={"html": own}
    )
    assert "problems" not in result["slots"][1]

    working = (
        "{% set t = states('sensor.temp') | float(0) %}"
        "<div class='cell'><div class='t-hero'>{{ t }}{{ unit }}</div>"
        "{{ sparkline(history('sensor.temp'), 'accent') }}"
        "{% for d in forecast('weather.home') %}{{ d.day }}{% endfor %}</div>"
    )
    await _call(
        api, "geekmagic__set_widget", view=view_id, slot=1, type="html", options={"html": working}
    )
    await store.async_update_view(
        view_id,
        widgets=[*store.views[view_id]["widgets"], {"type": "html", "slot": 2, "options": {}}],
    )
    result = await _call(api, "geekmagic__render_view", view=view_id)
    problems = {s["slot"]: s.get("problems") for s in result["slots"]}
    assert problems == {
        0: [unknown, "template error: UndefinedError: 'is_number' is undefined"],
        1: None,
        2: ["options.html is empty: the cell says No HTML configured"],
        3: ["empty"],
    }


@requires_engine
async def test_render_reports_text_past_the_cell(api: Agent, store: GeekMagicStore) -> None:
    """Nothing raises when text runs across the bezel: only the image shows it."""
    big = "<div class='cell'><div style='font-size: 60px; white-space: nowrap'>{}</div></div>"
    view_id = await store.async_create_view(
        name="V",
        layout="grid_2x2",
        widgets=[
            {"type": "html", "slot": 0, "options": {"html": big.format("Partly cloudy")}},
            {"type": "html", "slot": 1, "options": {"html": big.format("21°")}},
        ],
    )
    result = await _call(api, "geekmagic__render_view", view=view_id)
    problems = {s["slot"]: s.get("problems") for s in result["slots"]}
    (overflow,) = problems[0]
    assert re.fullmatch(r'text runs past the side of the cell: "Partly cloudy" by \d+px', overflow)
    assert problems[1] is None


async def test_render_reports_a_widget_that_failed(
    api: Agent, store: GeekMagicStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*_: Any) -> str:
        raise RuntimeError("boom")

    monkeypatch.setattr(ClockWidget, "render_html", boom)
    view_id = await store.async_create_view(
        name="V", layout="fullscreen", widgets=[{"type": "clock", "slot": 0}]
    )
    result = await _call(api, "geekmagic__render_view", view=view_id)
    assert result["slots"][0]["problems"] == ["the widget failed to render: RuntimeError: boom"]


@needs_core_api
async def test_render_links_to_the_png(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore, hass_client_no_auth
) -> None:
    """The link serves the PNG without a login, for a while; a made-up one is 404."""
    assert await async_setup_component(hass, "http", {})
    async_setup_render_view(hass)  # registers the view, now that there is HTTP
    client = await hass_client_no_auth()
    view_id = await store.async_create_view(
        name="V", layout="fullscreen", widgets=[{"type": "clock", "slot": 0}]
    )
    result = await _call(api, "geekmagic__render_view", view=view_id)
    url = result["image_url"]
    path = url[url.index("/api/") :]
    assert re.fullmatch(r"/api/geekmagic/render/[\w-]{22}\.png", path), path

    response = await client.get(path)
    assert response.status == 200
    assert response.content_type == "image/png"
    assert (await response.read()).startswith(b"\x89PNG")

    assert (await client.get("/api/geekmagic/render/guessed.png")).status == 404

    hass.data[DATA_RENDERS].clear()
    assert (await client.get(path)).status == 404


# =============================================================================
# Built around what agents do: one call per iteration, no echo, no scratch views
# =============================================================================

TEMPLATE = (
    "<div class='cell'><div class='t-label'>{{ name }}</div>"
    "<div class='t-hero'>{{ state }}{{ unit }}</div></div>"
)


async def test_reports_never_echo_a_template(api: Agent, store: GeekMagicStore) -> None:
    view_id = await store.async_create_view(name="V", layout="fullscreen")
    result = await _call(
        api, "geekmagic__set_widget", view=view_id, slot=0, type="html",
        entity_id="sensor.temp", options={"html": TEMPLATE},
    )  # fmt: skip
    assert TEMPLATE not in json.dumps(result)
    assert result["slots"][0] == {
        "slot": 0,
        "size": result["slots"][0]["size"],
        "type": "html",
        "entity_id": "sensor.temp",
        "html_chars": len(TEMPLATE),
    }
    # The list is compact too; one view reads in full
    listing = await _call(api, "geekmagic__get_views")
    assert TEMPLATE not in json.dumps(listing)
    assert listing["views"][0]["widgets"] == [
        {"slot": 0, "type": "html", "entity_id": "sensor.temp"}
    ]
    full = await _call(api, "geekmagic__get_views", view=view_id)
    assert full["view"]["widgets"][0]["options"]["html"] == TEMPLATE
    assert full["assigned_to"] == []


async def test_create_view_with_its_widgets(api: Agent, store: GeekMagicStore) -> None:
    created = await _call(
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
        await _call(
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


async def _html_view(store: GeekMagicStore, html: str = TEMPLATE, **options: Any) -> str:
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


async def test_edit_widget_patches(api: Agent, store: GeekMagicStore) -> None:
    view_id = await _html_view(store)
    await _call(
        api,
        "geekmagic__edit_widget",
        view=view_id,
        slot=0,
        options={"animate": True},
        html_edits=[
            {"old": "t-hero", "new": "t-value"},
            {"old": "{{ unit }}", "new": " {{ unit }}"},
        ],
    )
    widget = store.views[view_id]["widgets"][0]
    assert widget["options"] == {
        "html": TEMPLATE.replace("t-hero", "t-value").replace("{{ unit }}", " {{ unit }}"),
        "entity_id": "sensor.temp",
        "animate": True,
    }

    # null removes an option, "" a label; options it doesn't touch stay as stored
    await _call(api, "geekmagic__edit_widget", view=view_id, slot=0, options={"animate": None})
    assert "animate" not in store.views[view_id]["widgets"][0]["options"]
    await _call(api, "geekmagic__edit_widget", view=view_id, slot=1, label="")
    assert store.views[view_id]["widgets"][1] == {
        "type": "clock",
        "slot": 1,
        "options": {"legacy": 1},
    }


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
    view_id = await _html_view(store)
    before = json.dumps(store.views[view_id])
    with pytest.raises(HomeAssistantError, match=expected):
        await _call(api, "geekmagic__edit_widget", view=view_id, **{"slot": 0, **args})
    assert json.dumps(store.views[view_id]) == before  # nothing saved


async def test_render_view_tries_changes_without_saving(api: Agent, store: GeekMagicStore) -> None:
    view_id = await _html_view(store)
    before = json.dumps(store.views[view_id])
    result = await _call(
        api,
        "geekmagic__render_view",
        view=view_id,
        theme="night",
        set_widgets=[{"slot": 2, "type": "gauge", "entity_id": "sensor.humidity"}],
        edit_widgets=[{"slot": 0, "html_edits": [{"old": "t-hero", "new": "t-value"}]}],
        clear_slots=[1],
        states={"sensor.humidity": "unavailable"},
    )
    assert json.dumps(store.views[view_id]) == before
    assert result["theme"] == "night"
    # No label or text widget renders a Home Assistant template: no caveat
    assert result["draft"] == (
        "not saved: theme night; slot 1 cleared; slot 2 set; slot 0 edited; "
        "stand-in states for sensor.humidity"
    )
    problems = {s["slot"]: s.get("problems") for s in result["slots"]}
    assert problems[1] == ["empty"]
    assert problems[2] == ["sensor.humidity is unavailable"]

    saved = await _call(api, "geekmagic__render_view", view=view_id)
    assert "draft" not in saved
    labelled = await _call(
        api,
        "geekmagic__render_view",
        view=view_id,
        edit_widgets=[{"slot": 1, "label": "{{ states('sensor.temp') }}"}],
        states={"sensor.temp": "1"},
    )
    assert labelled["draft"].endswith(
        "(Home Assistant templates in labels and text widgets read the real states)"
    )

    with pytest.raises(HomeAssistantError, match=r"Not rendered:\n- set_widgets\[0\]\.type"):
        await _call(api, "geekmagic__render_view", view=view_id, set_widgets=[{"slot": 0}])
    with pytest.raises(HomeAssistantError, match=r"states\.sensor\.temp: a state is a string"):
        await _call(api, "geekmagic__render_view", view=view_id, states={"sensor.temp": [1]})


@requires_engine
async def test_stand_in_states_reach_the_render(api: Agent, store: GeekMagicStore) -> None:
    """A worst case tried on the saved view, not on a scratch copy."""
    hero = (
        "<div class='cell'><div style='font-size: 50px; white-space: nowrap'>"
        "{{ state }}</div></div>"
    )
    view_id = await _html_view(store, hero)
    fits = await _call(api, "geekmagic__render_view", view=view_id)
    assert "problems" not in fits["slots"][0]
    long = await _call(
        api, "geekmagic__render_view", view=view_id, states={"sensor.temp": "-12.5 °C"}
    )
    (overflow,) = long["slots"][0]["problems"]
    assert re.fullmatch(r'text runs past the side of the cell: "-12\.5 °C" by \d+px', overflow)


async def test_eval_template_shows_the_data(api: Agent, store: GeekMagicStore) -> None:
    result = await _call(
        api,
        "geekmagic__eval_template",
        template="{{ name }}={{ state }}{{ unit }} {% for d in forecast('weather.home') %}"
        "{{ d.condition }}/{{ d.templow }}{% endfor %}",
        entity_id="sensor.temp",
        forecasts={"weather.home": [{"condition": "rainy", "temperature": 9, "templow": 2}]},
    )
    assert result["output"] == "Room=21.5°C rainy/2"
    assert "problems" not in result

    stand_in = await _call(
        api, "geekmagic__eval_template", template="{{ states('sensor.temp') }}",
        states={"sensor.temp": {"state": "-3"}},
    )  # fmt: skip
    assert stand_in["output"] == "-3"

    picture = "<img src='data:image/png;base64,iVBORw0KGgo='>" + "x" * 5000
    capped = await _call(api, "geekmagic__eval_template", template=picture)
    assert capped["output"].startswith("<img src='data:…'>")
    assert capped["output"].endswith(" more characters)")

    broken = await _call(api, "geekmagic__eval_template", template="{{ 1 / 0 }}")
    assert broken["problems"] == ["template error: ZeroDivisionError: division by zero"]
    unknown = await _call(api, "geekmagic__eval_template", template="{{ as_timestamp(now) }}")
    assert "as_timestamp" in unknown["problems"][0]
    syntax = await _call(api, "geekmagic__eval_template", template="{{ oops")
    assert syntax["problems"][0].startswith("template syntax error")


async def test_unavailable_stand_ins_drop_readings(hass: HomeAssistant, api: Agent) -> None:
    """As in Home Assistant: an unavailable weather has no temperature left."""
    hass.states.async_set("weather.home", "sunny", {"temperature": 21, "friendly_name": "Home"})
    template = "{{ state_attr('weather.home', 'temperature') }}|{{ name }}|{{ state }}"
    down = await _call(
        api, "geekmagic__eval_template", template=template, entity_id="weather.home",
        states={"weather.home": "unavailable"},
    )  # fmt: skip
    assert down["output"] == "None|Home|unavailable"
    removed = await _call(
        api, "geekmagic__eval_template", template=template, entity_id="weather.home",
        states={"weather.home": {"attributes": {"temperature": None}}},
    )  # fmt: skip
    assert removed["output"] == "None|Home|sunny"


async def test_stand_in_histories(api: Agent, store: GeekMagicStore) -> None:
    """Charts and history() can be tried on a short, flat or missing history."""
    template = (
        "{% set h = history('sensor.temp') %}{{ h | length }}/{{ h.hours }}/{{ h.min }}/{{ h.max }}"
    )
    full = await _call(
        api, "geekmagic__eval_template", template=template,
        histories={"sensor.temp": [3, 1, 2]},
    )  # fmt: skip
    assert full["output"] == "3/24.0/1.0/3.0"
    short = await _call(
        api, "geekmagic__eval_template", template=template,
        histories={"sensor.temp": {"values": [5, 6], "hours": 7}},
    )  # fmt: skip
    assert short["output"] == "2/7.0/5.0/6.0"
    none = await _call(
        api, "geekmagic__eval_template", template=template, histories={"sensor.temp": []}
    )
    assert none["output"] == "0/0.0/None/None"

    view_id = await _html_view(store, template)
    draft = await _call(
        api, "geekmagic__render_view", view=view_id, histories={"sensor.temp": [1, 2]}
    )
    assert draft["draft"] == "not saved: stand-in history for sensor.temp"
    with pytest.raises(HomeAssistantError, match=r"histories\.sensor\.temp\.hours: above 0"):
        await _call(
            api, "geekmagic__render_view", view=view_id,
            histories={"sensor.temp": {"values": [1], "hours": 48}},
        )  # fmt: skip
    with pytest.raises(HomeAssistantError, match=r"histories\.sensor\.temp: histories: expected"):
        await _call(api, "geekmagic__render_view", view=view_id, histories={"sensor.temp": ["a"]})


async def test_eval_template_runs_in_a_views_cell(api: Agent, store: GeekMagicStore) -> None:
    """With view and slot: that cell's size, its template and its entity."""
    view_id = await _html_view(store, "{{ name }} {{ state }}")
    result = await _call(api, "geekmagic__eval_template", view=view_id, slot=0)
    assert result["output"] == "Room 21.5"
    width, height = (int(n) for n in result["cell"].split("x"))
    assert width < 130 and height < 130  # a quadrant, not the whole screen
    other = await _call(
        api, "geekmagic__eval_template", view=view_id, slot=0, template="{{ unit }}"
    )
    assert other["output"] == "°C"
    with pytest.raises(HomeAssistantError, match="that slot has no html template"):
        await _call(api, "geekmagic__eval_template", view=view_id, slot=1)
    with pytest.raises(HomeAssistantError, match="slot: which slot of V to run in, 0 to 3"):
        await _call(api, "geekmagic__eval_template", view=view_id)
    with pytest.raises(HomeAssistantError, match="slot: give view too"):
        await _call(api, "geekmagic__eval_template", template="x", slot=0)
    with pytest.raises(HomeAssistantError, match="template: give one, or view and slot"):
        await _call(api, "geekmagic__eval_template")


ANIMATED = (
    "<style>@keyframes spin { to { transform: rotate(360deg); } }"
    ".s { width: 60px; height: 20px; background: var(--primary); "
    "animation: spin 1.6s linear infinite; }</style><div class='cell'><div class='s'></div></div>"
)


@requires_engine
async def test_animated_view_reports_its_loop(api: Agent, store: GeekMagicStore) -> None:
    """Frames to look at, and whether a display can play the GIF."""
    still = await _html_view(store, ANIMATED)
    report = await _call(api, "geekmagic__render_view", view=still)
    assert "animation" not in report
    assert report["slots"][0]["problems"] == [
        "the template has @keyframes but options.animate is off: it shows a still"
    ]

    view_id = await _html_view(store, ANIMATED, animate=True)
    report = await _call(api, "geekmagic__render_view", view=view_id)
    assert "problems" not in report["slots"][0]
    animation = report["animation"]
    assert animation["loop_seconds"] == 1.6
    assert animation["fps"] == 10
    assert 0 < animation["gif_kb"] <= animation["max_kb"] == 400
    assert "problem" not in animation
    assert animation["displays"] == "on no display yet"
    assert animation["frames"].startswith("8 of its 16 frames")
    every = await _call(api, "geekmagic__render_view", view=view_id, frames=60)
    assert every["animation"]["frames"].startswith("16 of its 16 frames")


async def test_animation_report_flags_an_oversized_gif(hass: HomeAssistant) -> None:
    rendered = Rendered(b"png", {}, True, 2.0, 10, 20, gif=b"x" * (500 * 1024), sheet=b"png")
    MockConfigEntry(domain=DOMAIN, title="Desk", options={"assigned_views": ["v"]}).add_to_hass(
        hass
    )
    MockConfigEntry(
        domain=DOMAIN,
        title="Hall",
        options={"assigned_views": ["v"], "enable_animations": True},
    ).add_to_hass(hass)
    report = _animation_report(hass, rendered, "v")
    assert report["displays"] == {
        "Desk": "shows its first frame: its Animations switch is off",
        "Hall": "plays it",
    }
    assert report["gif_kb"] == 500
    assert report["problem"].startswith(
        "the GIF is 500 KB, over the display's 400 KB upload: it shows the first frame"
    )
    failed = _animation_report(hass, Rendered(b"png", {}, True, 2.0, 10, 20))
    assert failed["problem"] == "a frame failed to render: displays get the still"


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({"assigned_views": ["a", "b"], "screen_cycle_interval": 30},
         "on screen now for 30 s, then it cycles on through its 2 views"),
        ({"assigned_views": ["a"], "screen_cycle_interval": 30},
         "on screen now, until something else is shown (it doesn't cycle)"),
        ({"assigned_views": ["a", "b"]},
         "on screen now, until something else is shown (it doesn't cycle)"),
    ],
)  # fmt: skip
def test_showing_note(options: dict[str, Any], expected: str) -> None:
    view = {"layout": "fullscreen", "widgets": []}
    assert _showing_note(options, view) == expected
    animated = {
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

    added = await _call(api, "geekmagic__assign_views", display="Desk", add=["second", "first"])
    assert [v["view_id"] for v in added["assigned_views"]] == [first, second]
    removed = await _call(api, "geekmagic__assign_views", display="Desk", remove=["First"])
    assert entry.options["assigned_views"] == [second]
    assert removed["assigned_views"] == [{"view_id": second, "name": "Second"}]

    with pytest.raises(HomeAssistantError, match="not both"):
        await _call(api, "geekmagic__assign_views", display="Desk", views=[first], add=[first])
    with pytest.raises(HomeAssistantError, match="Give add, remove or views"):
        await _call(api, "geekmagic__assign_views", display="Desk", show="Second")
    with pytest.raises(HomeAssistantError, match="isn't in the display's new list"):
        await _call(api, "geekmagic__assign_views", display="Desk", add=[first], show=elsewhere)
    with pytest.raises(HomeAssistantError, match="Nothing changed: Desk isn't connected"):
        await _call(api, "geekmagic__assign_views", display="Desk", add=[first], show=first)
    assert entry.options["assigned_views"] == [second]  # nothing changed


async def test_delete_view_only_when_no_display_has_it(
    hass: HomeAssistant, api: Agent, store: GeekMagicStore
) -> None:
    shown = await store.async_create_view(name="Shown")
    scratch = await store.async_create_view(name="Scratch")
    MockConfigEntry(domain=DOMAIN, title="Desk", options={"assigned_views": [shown]}).add_to_hass(
        hass
    )
    with pytest.raises(HomeAssistantError, match='"Shown" is assigned to Desk: take it off'):
        await _call(api, "geekmagic__delete_view", view="Shown")
    assert await _call(api, "geekmagic__delete_view", view="scratch") == {
        "deleted": scratch,
        "name": "Scratch",
    }
    assert set(store.views) == {shown}
