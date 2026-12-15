"""Per-display view overrides and ``display`` template context (issue #345)."""

from __future__ import annotations

from copy import deepcopy
from typing import Any
from unittest.mock import MagicMock

from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.geekmagic.const import (
    CONF_LAYOUT,
    CONF_VIEW_OVERRIDES,
    CONF_WIDGETS,
    DOMAIN,
    LAYOUT_GRID_2X2,
)
from custom_components.geekmagic.coordinator import GeekMagicCoordinator
from custom_components.geekmagic.frame import FrameInputs, resolve_display_context
from custom_components.geekmagic.runtime import STORE_KEY
from custom_components.geekmagic.services import (
    normalize_view_overrides,
    set_view_overrides,
    with_assigned_views,
    with_view_overrides,
)
from custom_components.geekmagic.store import GeekMagicStore
from custom_components.geekmagic.templating import WidgetTemplates
from custom_components.geekmagic.view import (
    apply_view_overrides,
    build_layout,
)
from custom_components.geekmagic.websocket import async_register_websocket_commands
from custom_components.geekmagic.widgets.base import WidgetConfig
from custom_components.geekmagic.widgets.entity import EntityWidget
from custom_components.geekmagic.widgets.html import (
    HtmlWidget,
    _render_template,
    template_unknown_names,
)
from custom_components.geekmagic.widgets.state import WidgetState


class TestApplyViewOverrides:
    """Pure view override application."""

    def test_overrides_entity_and_label_without_mutating_source(self):
        view = {
            "id": "room",
            "name": "Room",
            CONF_LAYOUT: LAYOUT_GRID_2X2,
            CONF_WIDGETS: [
                {"type": "clock", "slot": 0, "label": "{{ display.area_name }}"},
                {"type": "entity", "slot": 1, "entity_id": "sensor.living_temp", "label": "Living"},
                {"type": "entity", "slot": 2, "entity_id": "sensor.living_humidity"},
            ],
        }
        snapshot = deepcopy(view)

        effective = apply_view_overrides(
            view,
            {
                "1": {"entity_id": "sensor.bedroom_temp", "label": "Bedroom"},
                "2": {"entity_id": "sensor.bedroom_humidity"},
            },
        )

        # Shared store view is untouched
        assert view == snapshot
        assert effective[CONF_WIDGETS][0] == view[CONF_WIDGETS][0]
        assert effective[CONF_WIDGETS][1]["entity_id"] == "sensor.bedroom_temp"
        assert effective[CONF_WIDGETS][1]["label"] == "Bedroom"
        assert effective[CONF_WIDGETS][2]["entity_id"] == "sensor.bedroom_humidity"
        assert "label" not in effective[CONF_WIDGETS][2]

    def test_empty_overrides_returns_same_view(self):
        view = {CONF_WIDGETS: [{"type": "entity", "slot": 0, "entity_id": "sensor.a"}]}
        assert apply_view_overrides(view, None) is view
        assert apply_view_overrides(view, {}) is view


class TestOverrideHelpers:
    """Normalization and pruning of ``view_overrides``."""

    def test_normalize_drops_empty_and_invalid_entries(self):
        cleaned = normalize_view_overrides(
            {
                "v1": {
                    "0": {"entity_id": "  sensor.temp  ", "label": "  "},
                    "1": {"entity_id": "", "label": ""},
                    "-1": {"entity_id": "sensor.bad"},
                    "abc": {"entity_id": "sensor.bad"},
                },
                "v2": {},
            }
        )
        assert cleaned == {"v1": {"0": {"entity_id": "sensor.temp"}}}

    def test_with_assigned_views_prunes_removed_view_overrides(self):
        options = {
            "assigned_views": ["v1", "v2"],
            CONF_VIEW_OVERRIDES: {
                "v1": {"0": {"entity_id": "sensor.a"}},
                "v2": {"0": {"entity_id": "sensor.b"}},
            },
        }
        updated = with_assigned_views(options, ["v1"])
        assert updated[CONF_VIEW_OVERRIDES] == {"v1": {"0": {"entity_id": "sensor.a"}}}

        cleared = with_assigned_views(options, [])
        assert CONF_VIEW_OVERRIDES not in cleared

    def test_with_view_overrides_drops_key_when_empty(self):
        options = {
            "assigned_views": ["v1"],
            CONF_VIEW_OVERRIDES: {"v1": {"0": {"entity_id": "sensor.a"}}},
        }
        updated = with_view_overrides(options, {})
        assert CONF_VIEW_OVERRIDES not in updated


class TestDisplayContext:
    """``resolve_display_context`` and template exposure."""

    async def test_resolve_display_context_with_device_and_area(self, hass):
        entry = MockConfigEntry(domain=DOMAIN, title="Desk Display", data={"host": "1.2.3.4"})
        entry.add_to_hass(hass)

        area_reg = ar.async_get(hass)
        area = area_reg.async_create("Office")

        dev_reg = dr.async_get(hass)
        device = dev_reg.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, "1.2.3.4")},
            name="SmallTV Pro",
        )
        dev_reg.async_update_device(device.id, area_id=area.id, name_by_user="Office TV")

        ctx = resolve_display_context(hass, entry)
        assert ctx == {
            "device_id": device.id,
            "name": "Office TV",
            "area_id": area.id,
            "area_name": "Office",
        }

    async def test_resolve_display_context_without_entry_returns_empty_strings(self, hass):
        assert resolve_display_context(hass, None) == {
            "device_id": "",
            "name": "",
            "area_id": "",
            "area_name": "",
        }

    async def test_widget_templates_expose_display(self, hass):
        widget = EntityWidget(
            WidgetConfig(
                widget_type="entity",
                slot=0,
                entity_id="sensor.temp",
                label="{{ display.area_name }} ({{ display.name }})",
            )
        )
        templates = WidgetTemplates(hass)
        rendered = templates.async_render(
            widget,
            display={
                "device_id": "dev-1",
                "name": "Office TV",
                "area_id": "office",
                "area_name": "Office",
            },
        )
        assert rendered["{{ display.area_name }} ({{ display.name }})"] == "Office (Office TV)"

    def test_html_widget_exposes_display_and_recognizes_name(self):
        source = "<div>{{ display.area_name }} - {{ display.device_id }}</div>"
        assert template_unknown_names(source) == []

        state = WidgetState(
            display={
                "device_id": "dev-42",
                "name": "Kitchen Display",
                "area_id": "kitchen",
                "area_name": "Kitchen",
            }
        )
        assert _render_template(source, state) == "<div>Kitchen - dev-42</div>"

        # Default empty display does not error
        assert _render_template(source, WidgetState()) == "<div> - </div>"

    def test_html_widget_entity_override_replaces_options_entity_id(self):
        view: dict[str, Any] = {
            CONF_LAYOUT: LAYOUT_GRID_2X2,
            CONF_WIDGETS: [
                {
                    "type": "html",
                    "slot": 0,
                    "options": {
                        "entity_id": "sensor.living_temp",
                        "html": "<div>{{ state }}</div>",
                    },
                }
            ],
        }
        overridden = apply_view_overrides(view, {"0": {"entity_id": "sensor.bedroom_temp"}})
        # Original view's options dict is not mutated
        assert view[CONF_WIDGETS][0]["options"]["entity_id"] == "sensor.living_temp"
        assert overridden[CONF_WIDGETS][0]["options"]["entity_id"] == "sensor.bedroom_temp"

        layout = build_layout(overridden)
        widget = layout.slots[0].widget
        assert isinstance(widget, HtmlWidget)
        assert widget.dynamic_entity_id == "sensor.bedroom_temp"
        assert widget.get_entities() == ["sensor.bedroom_temp"]

    async def test_html_widget_dynamic_states_from_display_area_id(self, hass):
        """The exact issue #345 template: dynamic entity IDs derived from display.area_id."""
        hass.states.async_set(
            "sensor.room_map",
            "ok",
            {
                "rooms": {
                    "bedroom": {
                        "temperature": "sensor.bedroom_temp",
                        "humidity": "sensor.bedroom_humidity",
                    }
                }
            },
        )
        hass.states.async_set("sensor.bedroom_temp", "21.4")
        hass.states.async_set("sensor.bedroom_humidity", "48")

        source = (
            "{% set room = state_attr('sensor.room_map', 'rooms')[display.area_id] %}"
            "<div>{{ display.area_name }}</div>"
            "<div>{{ states(room.temperature) }}° · {{ states(room.humidity) }} %</div>"
        )
        layout = build_layout(
            {
                CONF_LAYOUT: LAYOUT_GRID_2X2,
                CONF_WIDGETS: [{"type": "html", "slot": 0, "options": {"html": source}}],
            }
        )
        inputs = FrameInputs(
            hass,
            display={
                "device_id": "dev-bed",
                "name": "Bedroom TV",
                "area_id": "bedroom",
                "area_name": "Bedroom",
            },
        )
        states = inputs.widget_states(layout)
        widget = layout.slots[0].widget
        assert isinstance(widget, HtmlWidget)
        rendered = _render_template(source, states[0], widget.dynamic_entity_id)
        assert rendered == "<div>Bedroom</div><div>21.4° · 48 %</div>"


class TestCoordinatorAndWebsocketOverrides:
    """End-to-end coordinator + websocket behavior for per-display overrides."""

    async def test_two_coordinators_share_one_view_with_different_overrides(self, hass):
        shared_view = {
            "id": "room",
            "name": "Room",
            CONF_LAYOUT: LAYOUT_GRID_2X2,
            CONF_WIDGETS: [
                {"type": "entity", "slot": 0, "entity_id": "sensor.living_temp", "label": "Living"},
            ],
        }
        store = MagicMock()
        store.get_view = MagicMock(side_effect=lambda vid: shared_view if vid == "room" else None)
        hass.data[STORE_KEY] = store

        device = MagicMock()
        device.host = "192.168.1.10"

        living = GeekMagicCoordinator(hass, device, {"assigned_views": ["room"]})
        bedroom = GeekMagicCoordinator(
            hass,
            device,
            {
                "assigned_views": ["room"],
                CONF_VIEW_OVERRIDES: {
                    "room": {"0": {"entity_id": "sensor.bedroom_temp", "label": "Bedroom"}}
                },
            },
        )

        living_widget = living._layouts[0].slots[0].widget
        bedroom_widget = bedroom._layouts[0].slots[0].widget
        assert living_widget is not None and bedroom_widget is not None
        assert living_widget.config.entity_id == "sensor.living_temp"
        assert living_widget.config.label == "Living"
        assert bedroom_widget.config.entity_id == "sensor.bedroom_temp"
        assert bedroom_widget.config.label == "Bedroom"

    async def test_websocket_set_view_overrides_and_cleanup(self, hass, hass_ws_client):
        store = GeekMagicStore(hass)
        await store.async_load()
        view_id = await store.async_create_view(
            name="Room",
            layout=LAYOUT_GRID_2X2,
            widgets=[{"type": "entity", "slot": 0, "entity_id": "sensor.living_temp"}],
        )
        hass.data[STORE_KEY] = store
        async_register_websocket_commands(hass)

        entry = MockConfigEntry(
            domain=DOMAIN,
            title="Bedroom Display",
            data={"host": "192.168.1.50"},
            options={"assigned_views": [view_id]},
        )
        entry.add_to_hass(hass)

        client = await hass_ws_client(hass)

        # Save override
        await client.send_json(
            {
                "id": 1,
                "type": "geekmagic/devices/set_view_overrides",
                "entry_id": entry.entry_id,
                "view_id": view_id,
                "overrides": {"0": {"entity_id": "sensor.bedroom_temp", "label": "Bedroom"}},
            }
        )
        resp = await client.receive_json()
        assert resp["success"] is True
        assert resp["result"]["view_overrides"] == {
            view_id: {"0": {"entity_id": "sensor.bedroom_temp", "label": "Bedroom"}}
        }

        # Devices list exposes view_overrides
        await client.send_json({"id": 2, "type": "geekmagic/devices/list"})
        list_resp = await client.receive_json()
        assert list_resp["success"] is True
        assert list_resp["result"]["devices"][0]["view_overrides"] == {
            view_id: {"0": {"entity_id": "sensor.bedroom_temp", "label": "Bedroom"}}
        }

        # Rejects unassigned view
        await client.send_json(
            {
                "id": 3,
                "type": "geekmagic/devices/set_view_overrides",
                "entry_id": entry.entry_id,
                "view_id": "not_assigned",
                "overrides": {"0": {"entity_id": "sensor.x"}},
            }
        )
        err_resp = await client.receive_json()
        assert err_resp["success"] is False
        assert err_resp["error"]["code"] == "not_assigned"

        # Unassigning the view prunes its overrides
        await client.send_json(
            {
                "id": 4,
                "type": "geekmagic/devices/assign_views",
                "entry_id": entry.entry_id,
                "view_ids": [],
            }
        )
        assign_resp = await client.receive_json()
        assert assign_resp["success"] is True
        assert CONF_VIEW_OVERRIDES not in entry.options

    async def test_set_view_overrides_helper_clears_when_empty(self, hass):
        entry = MockConfigEntry(
            domain=DOMAIN,
            title="Office",
            data={"host": "1.2.3.4"},
            options={
                "assigned_views": ["v1"],
                CONF_VIEW_OVERRIDES: {"v1": {"0": {"entity_id": "sensor.a"}}},
            },
        )
        entry.add_to_hass(hass)

        result = set_view_overrides(hass, entry, "v1", {})
        assert result == {}
        assert CONF_VIEW_OVERRIDES not in entry.options
