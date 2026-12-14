"""GeekMagic Display integration for Home Assistant."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.importlib import async_import_module

from .const import CONF_FIRMWARE_VERSION, CONF_MODEL_NAME, CONF_PROFILE_ID, DOMAIN
from .coordinator import GeekMagicCoordinator
from .device import GeekMagicDevice
from .engine_probe import async_engine_ready, async_start_engine_probe
from .panel import async_register_panel
from .services import async_register_services
from .store import GeekMagicStore
from .websocket import async_register_websocket_commands

_LOGGER = logging.getLogger(__name__)

LEGACY_PREVIEW_MODEL = "SmallTV Pro"

# Schema for integrations configured via UI only (no YAML support)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# Platforms for device control entities and image output
PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.IMAGE,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.BUTTON,
    Platform.SWITCH,
]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the GeekMagic domain.

    This is called once when the integration is first loaded.
    It initializes the global store, WebSocket commands, and panel.

    Args:
        hass: Home Assistant instance
        config: Configuration dictionary

    Returns:
        True if setup successful
    """
    _LOGGER.debug("Setting up GeekMagic domain")

    # Before anything can render (a coordinator, or the panel preview
    # even with every display offline): hold the rendering engine out of
    # this process until a throwaway child has rendered a frame with it.
    # A native crash in the engine would otherwise take Home Assistant
    # down with it (issue #262).
    async_start_engine_probe(hass)

    # Initialize domain data
    hass.data.setdefault(DOMAIN, {})

    # Initialize global store for views
    store = GeekMagicStore(hass)
    await store.async_load()
    hass.data[DOMAIN]["store"] = store

    # Register WebSocket commands
    async_register_websocket_commands(hass)

    # Serve the AI tools' renders (the tools themselves are in llm.py)
    await _async_setup_render_view(hass)

    # Register custom panel
    await async_register_panel(hass)

    # Register notify service
    async def async_handle_notify(call):
        """Handle the notify service call."""
        device_ids = call.data.get("device_id")
        if not isinstance(device_ids, list):
            device_ids = [device_ids]

        # Get device registry to map device_ids to config entries
        dev_reg = dr.async_get(hass)

        for device_id in device_ids:
            device = dev_reg.async_get(device_id)
            if not device:
                continue

            # Find config entry for this device
            for entry_id in device.config_entries:
                if entry_id in hass.data[DOMAIN]:
                    coordinator = hass.data[DOMAIN][entry_id]
                    if isinstance(coordinator, GeekMagicCoordinator):
                        try:
                            await coordinator.trigger_notification(call.data)
                        except Exception:
                            _LOGGER.exception(
                                "Failed to send notification to device %s",
                                device_id,
                            )

    hass.services.async_register(DOMAIN, "notify", async_handle_notify)
    async_register_services(hass)

    _LOGGER.info("GeekMagic domain setup complete")
    return True


async def _async_setup_render_view(hass: HomeAssistant) -> None:
    """Serve the AI render tool's images, on cores that offer the tools.

    Imported in the executor, and optional: on cores before 2025.6,
    ``homeassistant.helpers.llm`` imports the conversation integration,
    whose requirements (hassil) a minimal install may not have. Displays
    must keep working there; those cores have no AI tools anyway.
    """
    try:
        module = await async_import_module(hass, f"{__package__}.ai")
    except ImportError as err:
        _LOGGER.debug("GeekMagic AI tools unavailable on this Home Assistant: %s", err)
        return
    except Exception:
        # The AI tools are optional: whatever breaks them must not cost the displays
        _LOGGER.exception("GeekMagic AI tools failed to load")
        return
    try:
        module.async_setup_render_view(hass)
    except Exception:
        _LOGGER.exception("GeekMagic AI tools' render links failed to set up")


def _device_by_identifier(
    dev_reg: dr.DeviceRegistry, entry_id: str, value: str
) -> dr.DeviceEntry | None:
    """The device of this config entry carrying ``(DOMAIN, value)``.

    Uses the public ``async_entries_for_config_entry`` helper: the
    ``async_get_device`` lookup and mapping access to ``devices`` are
    both deprecated and raise under newer cores, while the replacement
    lookups do not exist on the oldest cores this integration supports.
    Every device this cleanup cares about belongs to the entry anyway.
    """
    for device in dr.async_entries_for_config_entry(dev_reg, entry_id):
        if (DOMAIN, value) in device.identifiers:
            return device
    return None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up GeekMagic from a config entry.

    Args:
        hass: Home Assistant instance
        entry: Config entry

    Returns:
        True if setup successful
    """
    # Ensure domain is set up
    if DOMAIN not in hass.data:
        await async_setup(hass, {})

    host = entry.data[CONF_HOST]
    _LOGGER.debug("Setting up GeekMagic integration for %s", host)

    session = async_get_clientsession(hass)
    device = GeekMagicDevice(host, session=session)

    # Test connection - raise ConfigEntryNotReady if device is offline
    # This allows HA to automatically retry instead of showing a "Setup Error"
    result = await device.test_connection()
    if not result:
        raise ConfigEntryNotReady(
            f"Could not connect to GeekMagic device at {host}: {result.message}"
        )

    _LOGGER.debug("Successfully connected to GeekMagic device at %s", host)

    # Detect firmware profile and persist it for offline options/UI flows.
    await device.detect_model()
    detected_data = {
        CONF_PROFILE_ID: device.profile_id,
        CONF_MODEL_NAME: device.model_name,
        CONF_FIRMWARE_VERSION: device.firmware_version,
    }
    if any(entry.data.get(key) != value for key, value in detected_data.items()):
        hass.config_entries.async_update_entry(
            entry,
            data={**entry.data, **detected_data},
        )

    # Create coordinator
    coordinator = GeekMagicCoordinator(
        hass=hass,
        device=device,
        options=dict(entry.options),
        config_entry=entry,
    )

    # The first refresh renders a frame: it needs the engine verdict.
    # Usually instant (a cached pass); a real self-test takes a fraction
    # of a second, and the first frame should not be the wrong screen.
    await async_engine_ready(hass)

    # Do first refresh
    _LOGGER.debug("Performing first refresh for %s", host)
    await coordinator.async_config_entry_first_refresh()

    # Store coordinator
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    # Set up options update listener
    entry.async_on_unload(entry.add_update_listener(async_options_update_listener))

    # Older versions keyed the preview image by host, so following a moved
    # display would register a second image entity. Move the existing one to
    # the entry id before the image platform looks it up.
    _async_migrate_preview_unique_id(hass, entry)

    # Set up platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    _async_cleanup_legacy_preview_device(hass, entry, device)

    _LOGGER.info("GeekMagic integration successfully set up for %s", host)
    return True


def _async_migrate_preview_unique_id(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Re-key the preview image entity from the host to the config entry id.

    The host changes when a display gets a new DHCP lease and the user
    reconfigures its entry, while the entry id never does. Moving the
    registered entity rather than adding a new one keeps its entity id,
    history and any dashboard card that points at it. An entry that was
    already reconfigured under the old scheme can hold two preview
    entities; the one still matching the current host is the live one.
    """
    registry = er.async_get(hass)
    target = f"{entry.entry_id}_preview"
    candidates = [
        entity
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
        if entity.domain == "image" and entity.unique_id.endswith("_preview")
    ]
    if not candidates or any(entity.unique_id == target for entity in candidates):
        return

    live = next(
        (
            entity
            for entity in candidates
            if entity.unique_id == f"{entry.data.get(CONF_HOST)}_preview"
        ),
        candidates[0],
    )
    registry.async_update_entity(live.entity_id, new_unique_id=target)


def _async_cleanup_legacy_preview_device(
    hass: HomeAssistant,
    entry: ConfigEntry,
    device: GeekMagicDevice,
) -> None:
    """Remove duplicate devices created by the old preview image identifier.

    Older versions registered the preview image entity as a separate HA device
    using ``(DOMAIN, host)`` and a hardcoded ``SmallTV Pro`` model. Current
    entities all identify the physical display by config entry id, so those
    host-identifier devices are stale duplicates after users upgrade.
    """
    dev_reg = dr.async_get(hass)
    current_device = _device_by_identifier(dev_reg, entry.entry_id, entry.entry_id)

    legacy_identifier_values = {
        str(entry.data.get(CONF_HOST, "")),
        device.host,
        device.base_url,
    }
    for identifier_value in legacy_identifier_values:
        if not identifier_value or identifier_value == entry.entry_id:
            continue

        legacy_device = _device_by_identifier(dev_reg, entry.entry_id, identifier_value)
        if legacy_device is None:
            continue
        if current_device is not None and legacy_device.id == current_device.id:
            continue
        if entry.entry_id not in legacy_device.config_entries:
            continue
        if legacy_device.manufacturer != "GeekMagic" or legacy_device.model != LEGACY_PREVIEW_MODEL:
            continue

        _LOGGER.info(
            "Removing legacy duplicate GeekMagic preview device %s for %s",
            legacy_device.id,
            entry.title,
        )
        dev_reg.async_remove_device(legacy_device.id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry.

    Args:
        hass: Home Assistant instance
        entry: Config entry

    Returns:
        True if unload successful
    """
    host = entry.data.get(CONF_HOST, "unknown")
    _LOGGER.debug("Unloading GeekMagic integration for %s", host)

    # Unload platforms
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    # Remove coordinator
    if unload_ok and entry.entry_id in hass.data.get(DOMAIN, {}):
        coordinator = hass.data[DOMAIN][entry.entry_id]
        coordinator.cancel_hold()
        coordinator.async_cleanup_listeners()
        del hass.data[DOMAIN][entry.entry_id]
        _LOGGER.debug("GeekMagic integration unloaded for %s", host)

    return unload_ok


async def async_options_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options update.

    Args:
        hass: Home Assistant instance
        entry: Config entry
    """
    host = entry.data.get(CONF_HOST, "unknown")
    _LOGGER.debug("Options updated for GeekMagic device %s", host)
    coordinator: GeekMagicCoordinator = hass.data[DOMAIN][entry.entry_id]
    coordinator.update_options(dict(entry.options))
    # Entities reflect the change now; the render below can take seconds.
    coordinator.async_notify_options_changed()
    # Trigger immediate refresh so device displays updated config
    await coordinator.async_request_refresh()


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle removal of an entry.

    Args:
        hass: Home Assistant instance
        entry: Config entry being removed
    """
    # Clean up any resources if needed
