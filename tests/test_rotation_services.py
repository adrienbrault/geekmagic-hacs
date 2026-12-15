"""Tests for the GeekMagic rotation view services."""

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.geekmagic import async_setup
from custom_components.geekmagic.const import DOMAIN
from custom_components.geekmagic.runtime import STORE_KEY

ADD_VIEW = "add_view_to_rotation"
REMOVE_VIEW = "remove_view_from_rotation"


@pytest.fixture
async def views_store(hass):
    """Set up the GeekMagic domain and return its global views store.

    The services are registered by ``async_setup``, so this exercises the
    real registration rather than calling the handlers directly.
    """
    with (
        patch("custom_components.geekmagic.async_start_engine_probe"),
        patch("custom_components.geekmagic.async_register_websocket_commands"),
        patch("custom_components.geekmagic.async_register_panel", AsyncMock()),
        patch("custom_components.geekmagic.GeekMagicStore.async_load", AsyncMock()),
        patch("custom_components.geekmagic.GeekMagicStore.async_save", AsyncMock()),
    ):
        assert await async_setup(hass, {})
    return hass.data[STORE_KEY]


def create_display(hass, host: str, name: str, options: dict | None = None):
    """Create a GeekMagic config entry and its device registry entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=name,
        data={"host": host},
        options=options or {},
    )
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, host)},
        name=name,
    )
    return entry, device


async def call_service(hass, service: str, device_id, view: str) -> None:
    """Call a rotation service and wait for it to finish."""
    await hass.services.async_call(
        DOMAIN,
        service,
        {"device_id": device_id, "view": view},
        blocking=True,
    )


class TestRotationServices:
    """Test adding and removing views from a display's rotation."""

    async def test_services_are_registered(self, hass, views_store):
        """Both rotation actions are available after setup."""
        assert hass.services.has_service(DOMAIN, ADD_VIEW)
        assert hass.services.has_service(DOMAIN, REMOVE_VIEW)

    async def test_add_by_name_appends_view(self, hass, views_store):
        """A view name from the rotation list adds that view."""
        view_id = await views_store.async_create_view("Office")
        entry, device = create_display(hass, "10.0.0.1", "Display")

        await call_service(hass, ADD_VIEW, device.id, "Office")

        assert entry.options["assigned_views"] == [view_id]

    async def test_add_by_id_appends_view(self, hass, views_store):
        """The internal view id is accepted too."""
        view_id = await views_store.async_create_view("Office")
        entry, device = create_display(hass, "10.0.0.1", "Display")

        await call_service(hass, ADD_VIEW, device.id, view_id)

        assert entry.options["assigned_views"] == [view_id]

    async def test_add_is_idempotent(self, hass, views_store):
        """Adding a view already in the rotation changes nothing."""
        view_id = await views_store.async_create_view("Office")
        entry, device = create_display(hass, "10.0.0.1", "Display")

        await call_service(hass, ADD_VIEW, device.id, "Office")
        await call_service(hass, ADD_VIEW, device.id, "Office")

        assert entry.options["assigned_views"] == [view_id]

    async def test_add_to_multiple_devices(self, hass, views_store):
        """A list of devices updates every one of them."""
        view_id = await views_store.async_create_view("Office")
        first_entry, first_device = create_display(hass, "10.0.0.1", "Display 1")
        second_entry, second_device = create_display(hass, "10.0.0.2", "Display 2")

        await call_service(hass, ADD_VIEW, [first_device.id, second_device.id], "Office")

        assert first_entry.options["assigned_views"] == [view_id]
        assert second_entry.options["assigned_views"] == [view_id]

    async def test_remove_preserves_view_order(self, hass, views_store):
        """Removing one view leaves the rotation order untouched."""
        first = await views_store.async_create_view("First")
        second = await views_store.async_create_view("Second")
        third = await views_store.async_create_view("Third")
        entry, device = create_display(
            hass,
            "10.0.0.1",
            "Display",
            {"assigned_views": [first, second, third]},
        )

        await call_service(hass, REMOVE_VIEW, device.id, "Second")

        assert entry.options["assigned_views"] == [first, third]

    async def test_remove_absent_view_is_idempotent(self, hass, views_store):
        """Removing a view that is not in the rotation changes nothing."""
        await views_store.async_create_view("Office")
        entry, device = create_display(hass, "10.0.0.1", "Display")

        await call_service(hass, REMOVE_VIEW, device.id, "Office")

        assert entry.options.get("assigned_views", []) == []

    async def test_unknown_view_raises(self, hass, views_store):
        """A name that matches no stored view fails clearly."""
        _, device = create_display(hass, "10.0.0.1", "Display")

        with pytest.raises(ServiceValidationError, match="was not found"):
            await call_service(hass, ADD_VIEW, device.id, "Missing")

    async def test_ambiguous_name_raises(self, hass, views_store):
        """Two views sharing a name require the id to disambiguate."""
        await views_store.async_create_view("Office")
        await views_store.async_create_view("Office")
        _, device = create_display(hass, "10.0.0.1", "Display")

        with pytest.raises(ServiceValidationError, match="ambiguous"):
            await call_service(hass, ADD_VIEW, device.id, "Office")

    async def test_unknown_device_raises(self, hass, views_store):
        """An unknown device id fails instead of silently doing nothing."""
        await views_store.async_create_view("Office")

        with pytest.raises(ServiceValidationError, match="was not found"):
            await call_service(hass, ADD_VIEW, "not-a-device", "Office")

    async def test_device_without_geekmagic_entry_raises(self, hass, views_store):
        """A device from another integration cannot be given a rotation."""
        await views_store.async_create_view("Office")
        other_entry = MockConfigEntry(domain="other_integration", data={})
        other_entry.add_to_hass(hass)
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=other_entry.entry_id,
            identifiers={("other_integration", "device")},
            name="Other device",
        )

        with pytest.raises(ServiceValidationError, match="not a GeekMagic display"):
            await call_service(hass, ADD_VIEW, device.id, "Office")

    async def test_names_ignore_case_and_spaces(self, hass, views_store):
        """A view is named as the panel shows it, whatever the case."""
        office = await views_store.async_create_view("Office")
        entry, device = create_display(hass, "10.0.0.1", "Display")

        await call_service(hass, ADD_VIEW, device.id, "  office ")

        assert entry.options["assigned_views"] == [office]

    async def test_removed_view_is_no_longer_skipped(self, hass, views_store):
        """Added back, a removed view cycles again instead of staying skipped."""
        first = await views_store.async_create_view("First")
        second = await views_store.async_create_view("Second")
        entry, device = create_display(
            hass,
            "10.0.0.1",
            "Display",
            {"assigned_views": [first, second], "skipped_views": [second]},
        )

        await call_service(hass, REMOVE_VIEW, device.id, "Second")
        assert entry.options["skipped_views"] == []

        await call_service(hass, ADD_VIEW, device.id, "Second")
        assert entry.options["assigned_views"] == [first, second]
        assert entry.options["skipped_views"] == []

    async def test_remove_by_id_after_the_view_is_deleted(self, hass, views_store):
        """A display can still drop the id of a view deleted from the store."""
        first = await views_store.async_create_view("First")
        entry, device = create_display(
            hass, "10.0.0.1", "Display", {"assigned_views": [first, "gone"]}
        )

        await call_service(hass, REMOVE_VIEW, device.id, "gone")

        assert entry.options["assigned_views"] == [first]
