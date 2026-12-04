"""``geekmagic__find_entities``: matching, ranking, numeric entities, areas."""

from __future__ import annotations

from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import Agent, call


async def test_find_entities(api: Agent) -> None:
    found = await call(api, "geekmagic__find_entities", domain="sensor")
    assert [e["entity_id"] for e in found["entities"]] == [
        "sensor.broken",
        "sensor.humidity",
        "sensor.temp",
    ]

    found = await call(api, "geekmagic__find_entities", query="room")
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
    found = await call(api, "geekmagic__find_entities", query="temp")
    assert [e["entity_id"] for e in found["entities"]] == [
        "sensor.temp",
        "sensor.backup_attempted",
    ]

    found = await call(api, "geekmagic__find_entities", widget_type="weather")
    assert [e["entity_id"] for e in found["entities"]] == ["weather.home"]

    found = await call(api, "geekmagic__find_entities", limit=1)
    assert len(found["entities"]) == 1
    assert found["total"] > 1


async def test_find_entities_for_a_gauge_reads_numbers(api: Agent) -> None:
    """A gauge on "off" shows no value: only entities that read as numbers."""
    api.hass.states.async_set("sensor.power", "unavailable", {"unit_of_measurement": "W"})
    found = await call(api, "geekmagic__find_entities", widget_type="gauge")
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

    found = await call(api, "geekmagic__find_entities", query="living")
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
